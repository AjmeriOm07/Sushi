import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from llm import groq_client
from llm.groq_client import LLMClient


class FakeEncoding:

    def encode(self, value, disallowed_special=()):
        return value.split()


class GroqClientUsageTests(unittest.TestCase):

    def setUp(self):
        with groq_client._USAGE_LOCK:
            groq_client._RECENT_USAGE.clear()
            groq_client._IN_FLIGHT_USAGE.clear()

    def test_completed_request_logs_token_counts_without_prompt_content(self):
        client = LLMClient.__new__(LLMClient)
        client.model = "openai/gpt-oss-120b"
        response = SimpleNamespace(usage=SimpleNamespace(
            prompt_tokens=321,
            completion_tokens=45,
            total_tokens=366,
        ))

        with patch("llm.groq_client.time.perf_counter", return_value=2.5):
            with self.assertLogs("llm.groq_client", level="INFO") as logs:
                client._record_usage(response, 2.0)

        self.assertEqual(
            client.last_usage,
            {
                "input_tokens": 321,
                "output_tokens": 45,
                "total_tokens": 366,
            },
        )
        self.assertIn("prompt_tokens=321", logs.output[0])
        self.assertIn("completion_tokens=45", logs.output[0])
        self.assertIn("total_tokens=366", logs.output[0])
        self.assertNotIn("prompt content", logs.output[0])

    def test_preflight_logs_token_sizes_without_logging_prompt_content(self):
        client = LLMClient.__new__(LLMClient)
        client.model = "openai/gpt-oss-120b"
        client.encoding = FakeEncoding()

        with self.assertLogs("llm.groq_client", level="INFO") as logs:
            metrics = client._estimate_request(
                messages=[
                    {"role": "system", "content": "system prompt"},
                    {"role": "user", "content": "private customer message"},
                    {"role": "tool", "content": "private product result"},
                ],
                tools=[{
                    "type": "function",
                    "function": {"name": "get_product"},
                }],
                max_tokens=256,
            )

        self.assertGreater(metrics["estimated_input_tokens"], 0)
        self.assertEqual(metrics["tool_count"], 1)
        self.assertEqual(metrics["tool_response_tokens"], 3)
        log_output = "\n".join(logs.output)
        self.assertIn("estimated_input_tokens=", log_output)
        self.assertIn("tool_definition_tokens=", log_output)
        self.assertIn("tool_response_tokens=", log_output)
        self.assertNotIn("private customer message", log_output)
        self.assertNotIn("private product result", log_output)
        client._release_reservation(metrics)

    def test_token_count_is_unavailable_without_model_tokenizer(self):
        client = LLMClient.__new__(LLMClient)
        client.model = "openai/gpt-oss-120b"
        client.encoding = None

        with self.assertLogs("llm.groq_client", level="INFO") as logs:
            metrics = client._estimate_request(
                [{"role": "user", "content": "question"}],
                tools=None,
                max_tokens=100,
            )

        self.assertIsNone(metrics["estimated_input_tokens"])
        self.assertIn("estimated_input_tokens=None", logs.output[0])

    def test_completion_limits_bound_text_and_tool_response_tokens(self):
        client = LLMClient.__new__(LLMClient)
        client.model = "openai/gpt-oss-120b"
        client.encoding = None
        text_response = SimpleNamespace(
            usage=SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
            ),
            choices=[SimpleNamespace(
                message=SimpleNamespace(content="Short answer"),
            )],
        )
        tool_response = SimpleNamespace(
            usage=SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
            ),
            choices=[SimpleNamespace(
                message=SimpleNamespace(content="", tool_calls=[]),
            )],
        )
        required_tool_response = SimpleNamespace(
            usage=SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
            ),
            choices=[SimpleNamespace(
                message=SimpleNamespace(content="", tool_calls=[]),
            )],
        )
        create = Mock(side_effect=[
            text_response,
            tool_response,
            required_tool_response,
        ])
        client.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create),
            ),
        )

        self.assertEqual(
            client.generate([{"role": "user", "content": "Hi"}]),
            "Short answer",
        )
        client.generate_with_tools(
            [{"role": "user", "content": "Find a product"}],
            [],
        )
        client.generate_with_tools(
            [{"role": "user", "content": "Remove a wishlist item"}],
            [{"type": "function", "function": {"name": "remove_wishlist_item"}}],
            tool_choice="required",
        )

        self.assertEqual(
            [
                call.kwargs["max_completion_tokens"]
                for call in create.call_args_list
            ],
            [256, 192, 192],
        )
        self.assertEqual(
            [call.kwargs["tool_choice"] for call in create.call_args_list[1:]],
            ["auto", "required"],
        )

    def test_rolling_usage_is_shared_across_llm_clients(self):
        first = LLMClient.__new__(LLMClient)
        first.model = "openai/gpt-oss-120b"
        second = LLMClient.__new__(LLMClient)
        second.model = "openai/gpt-oss-120b"
        second.encoding = FakeEncoding()

        response = SimpleNamespace(usage=SimpleNamespace(
            prompt_tokens=321,
            completion_tokens=45,
            total_tokens=366,
        ))
        with patch("llm.groq_client.time.perf_counter", return_value=2.5):
            first._record_usage(response, 2.0)

        with self.assertLogs("llm.groq_client", level="INFO") as logs:
            metrics = second._estimate_request(
                [{"role": "user", "content": "new request"}],
                tools=None,
                max_tokens=100,
            )

        self.assertEqual(metrics["rolling_60s_actual_tokens"], 366)
        self.assertIn("rolling_60s_actual_tokens=366", logs.output[0])
        second._release_reservation(metrics)


if __name__ == "__main__":
    unittest.main()
