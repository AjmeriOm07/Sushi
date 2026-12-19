
import json
import logging
import math
import os
import time
from collections import deque
from threading import Lock

from groq import Groq
from dotenv import load_dotenv

try:
    import tiktoken
except ImportError:
    tiktoken = None

load_dotenv()

logger = logging.getLogger(__name__)

TOKEN_ESTIMATE_MARGIN = 0.15
USAGE_WINDOW_SECONDS = 60
_RECENT_USAGE = {}
_IN_FLIGHT_USAGE = {}
_USAGE_LOCK = Lock()


class LLMClient:

    def __init__(self):
        self.provider = os.getenv("LLM_PROVIDER", "groq")

        if self.provider == "groq":
            api_key = os.getenv("GROQ_API_KEY")

            if not api_key:
                raise ValueError("GROQ_API_KEY missing in .env")

            self.client = Groq(api_key=api_key)

            self.model = os.getenv(
                "GROQ_MODEL",
                "openai/gpt-oss-120b"
            )

        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        self.encoding = self._load_encoding()
        self.last_usage = {}
        self.last_latency = 0.0

    def _load_encoding(self):
        if tiktoken is None:
            logger.warning(
                "Groq input-token estimates unavailable: tiktoken is not installed"
            )
            return None

        try:
            if self.model.startswith("openai/gpt-oss-"):
                return tiktoken.get_encoding("o200k_base")
            return tiktoken.encoding_for_model(self.model)
        except Exception as error:
            logger.warning(
                "Groq input-token estimates unavailable for model %s (%s)",
                self.model,
                type(error).__name__,
            )
            return None

    def _count_tokens(self, value):
        if self.encoding is None:
            return None
        return len(self.encoding.encode(str(value), disallowed_special=()))

    def _rolling_usage_snapshot(
        self,
        reservation_key=None,
        reserved_tokens=None,
    ):
        now = time.monotonic()
        with _USAGE_LOCK:
            recent = _RECENT_USAGE.setdefault(self.model, deque())
            while (
                recent
                and now - recent[0][0] >= USAGE_WINDOW_SECONDS
            ):
                recent.popleft()

            pending = _IN_FLIGHT_USAGE.setdefault(self.model, {})
            expired_keys = [
                key
                for key, (started_at, _) in pending.items()
                if now - started_at >= USAGE_WINDOW_SECONDS
            ]
            for key in expired_keys:
                del pending[key]

            actual_tokens = sum(tokens for _, tokens in recent)
            in_flight_tokens = sum(
                tokens for _, tokens in pending.values()
            )
            if reservation_key is not None:
                pending[reservation_key] = (now, reserved_tokens)
            return actual_tokens, in_flight_tokens

    def _release_reservation(self, metrics):
        reservation_key = metrics.get("reservation_key")
        if reservation_key is None:
            return
        with _USAGE_LOCK:
            pending = _IN_FLIGHT_USAGE.get(self.model, {})
            pending.pop(reservation_key, None)

    def _estimate_request(self, messages, tools, max_tokens):
        payload = {"messages": messages}
        if tools is not None:
            payload["tools"] = tools

        serialized_payload = json.dumps(
            payload,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        )
        raw_estimate = self._count_tokens(serialized_payload)
        estimated_input_tokens = (
            math.ceil(raw_estimate * (1 + TOKEN_ESTIMATE_MARGIN))
            if raw_estimate is not None
            else None
        )
        tool_definition_tokens = (
            self._count_tokens(json.dumps(
                tools,
                ensure_ascii=False,
                default=str,
                separators=(",", ":"),
            ))
            if tools is not None
            else 0
        )
        history_tokens = None
        tool_response_tokens = None
        rag_context_tokens = None
        memory_context_tokens = None

        if self.encoding is not None:
            history_tokens = 0
            tool_response_tokens = 0
            rag_context_tokens = 0
            memory_context_tokens = 0

            for message in messages:
                role = message.get("role")
                content = message.get("content")
                if not isinstance(content, str):
                    continue

                if role == "tool":
                    tool_response_tokens += self._count_tokens(content)
                elif role in {"user", "assistant"}:
                    if "UNTRUSTED REFERENCE DATA (JSON):" in content:
                        reference_data = self._reference_data(content)
                        if reference_data is not None:
                            rag_context_tokens += self._count_tokens(
                                reference_data.get(
                                    "retrieved_knowledge_base",
                                    "",
                                )
                            )
                            memory_context_tokens += self._count_tokens(
                                json.dumps({
                                    "previous_conversation_summary":
                                        reference_data.get(
                                            "previous_conversation_summary",
                                            "",
                                        ),
                                    "known_customer_information":
                                        reference_data.get(
                                            "known_customer_information",
                                            {},
                                        ),
                                },
                                    ensure_ascii=False,
                                    default=str,
                                    separators=(",", ":"),
                                )
                            )
                    else:
                        history_tokens += self._count_tokens(content)

        metrics = {
            "estimated_input_tokens": estimated_input_tokens,
            "tool_definition_tokens": tool_definition_tokens,
            "history_tokens": history_tokens,
            "rag_context_tokens": rag_context_tokens,
            "memory_context_tokens": memory_context_tokens,
            "tool_response_tokens": tool_response_tokens,
            "tool_count": len(tools) if tools is not None else 0,
            "message_count": len(messages),
            "max_completion_tokens": max_tokens,
        }
        if estimated_input_tokens is not None:
            reservation_key = id(metrics)
            reserved_tokens = estimated_input_tokens + max_tokens
            metrics["reservation_key"] = reservation_key
            actual_tokens, in_flight_tokens = self._rolling_usage_snapshot(
                reservation_key=reservation_key,
                reserved_tokens=reserved_tokens,
            )
            metrics["estimated_rolling_60s_after_request_tokens"] = (
                actual_tokens + in_flight_tokens + reserved_tokens
            )
        else:
            metrics["reservation_key"] = None
            metrics["estimated_rolling_60s_after_request_tokens"] = None
            actual_tokens, in_flight_tokens = self._rolling_usage_snapshot()

        metrics["rolling_60s_actual_tokens"] = actual_tokens
        metrics["rolling_60s_inflight_estimated_tokens"] = in_flight_tokens

        logger.info(
            "Groq request preflight: model=%s estimated_input_tokens=%s "
            "history_tokens=%s memory_context_tokens=%s rag_context_tokens=%s "
            "mcp_tools=%d tool_definition_tokens=%s tool_response_tokens=%s "
            "messages=%d max_completion_tokens=%d "
            "rolling_60s_actual_tokens=%d "
            "rolling_60s_inflight_estimated_tokens=%d "
            "estimated_rolling_60s_after_request_tokens=%s "
            "safety_margin_percent=%d",
            self.model,
            metrics["estimated_input_tokens"],
            metrics["history_tokens"],
            metrics["memory_context_tokens"],
            metrics["rag_context_tokens"],
            metrics["tool_count"],
            metrics["tool_definition_tokens"],
            metrics["tool_response_tokens"],
            metrics["message_count"],
            metrics["max_completion_tokens"],
            metrics["rolling_60s_actual_tokens"],
            metrics["rolling_60s_inflight_estimated_tokens"],
            metrics["estimated_rolling_60s_after_request_tokens"],
            int(TOKEN_ESTIMATE_MARGIN * 100),
        )
        return metrics

    @staticmethod
    def _reference_data(content):
        marker = "DATA BEGIN\n"
        if marker not in content:
            return None
        try:
            serialized = content.split(marker, 1)[1].rsplit("\nDATA END", 1)[0]
            result = json.loads(serialized)
        except (IndexError, json.JSONDecodeError):
            return None
        return result if isinstance(result, dict) else None

    def _record_usage(self, response, start_time, metrics=None):
        self.last_latency = time.perf_counter() - start_time

        usage = response.usage

        self.last_usage = {
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens
        }
        self._release_reservation(metrics or {})
        with _USAGE_LOCK:
            _RECENT_USAGE.setdefault(self.model, deque()).append((
                time.monotonic(),
                usage.total_tokens,
            ))

        metrics = metrics or {}
        rolling_actual_tokens, rolling_inflight_tokens = (
            self._rolling_usage_snapshot()
        )
        logger.info(
            "Groq request usage: model=%s prompt_tokens=%d "
            "completion_tokens=%d total_tokens=%d "
            "estimated_input_tokens=%s mcp_tools=%s "
            "tool_definition_tokens=%s history_tokens=%s "
            "rag_context_tokens=%s tool_response_tokens=%s "
            "rolling_60s_actual_tokens=%d "
            "rolling_60s_inflight_estimated_tokens=%d latency_seconds=%.3f",
            self.model,
            usage.prompt_tokens,
            usage.completion_tokens,
            usage.total_tokens,
            metrics.get("estimated_input_tokens"),
            metrics.get("tool_count"),
            metrics.get("tool_definition_tokens"),
            metrics.get("history_tokens"),
            metrics.get("rag_context_tokens"),
            metrics.get("tool_response_tokens"),
            rolling_actual_tokens,
            rolling_inflight_tokens,
            self.last_latency,
        )

    def _record_failure(self, start_time, metrics, error):
        self.last_latency = time.perf_counter() - start_time
        self._release_reservation(metrics)
        rolling_actual_tokens, rolling_inflight_tokens = (
            self._rolling_usage_snapshot()
        )
        logger.warning(
            "Groq request failed: model=%s error_type=%s "
            "estimated_input_tokens=%s mcp_tools=%d "
            "tool_definition_tokens=%s history_tokens=%s "
            "rag_context_tokens=%s tool_response_tokens=%s "
            "rolling_60s_actual_tokens=%d "
            "rolling_60s_inflight_estimated_tokens=%d "
            "estimated_rolling_60s_after_request_tokens=%s "
            "latency_seconds=%.3f",
            self.model,
            type(error).__name__,
            metrics["estimated_input_tokens"],
            metrics["tool_count"],
            metrics["tool_definition_tokens"],
            metrics["history_tokens"],
            metrics["rag_context_tokens"],
            metrics["tool_response_tokens"],
            rolling_actual_tokens,
            rolling_inflight_tokens,
            metrics["estimated_rolling_60s_after_request_tokens"],
            self.last_latency,
        )

    def generate(self, messages: list[dict], max_tokens: int = 256) -> str:
        """Generate a normal text response."""

        metrics = self._estimate_request(messages, tools=None, max_tokens=max_tokens)
        start_time = time.perf_counter()

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.5,
                max_completion_tokens=max_tokens
            )
        except Exception as error:
            self._record_failure(start_time, metrics, error)
            raise

        self._record_usage(response, start_time, metrics)

        return response.choices[0].message.content or ""

    def generate_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        max_tokens: int = 192,
        tool_choice: str = "auto",
    ):
        """Generate a response with optional tool calls."""

        metrics = self._estimate_request(
            messages,
            tools=tools,
            max_tokens=max_tokens,
        )
        start_time = time.perf_counter()

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                tool_choice=tool_choice,
                temperature=0.5,
                max_completion_tokens=max_tokens
            )
        except Exception as error:
            self._record_failure(start_time, metrics, error)
            raise

        self._record_usage(response, start_time, metrics)

        return response.choices[0].message



