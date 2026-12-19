import json
import math
import os
import unittest
from io import BytesIO
from urllib.error import URLError
from unittest.mock import patch

from app.services.message_router import MessageRouter


class MessageRouterTests(unittest.TestCase):

    def setUp(self):
        self.router = MessageRouter(timeout=17)

    def test_ollama_configuration_can_be_overridden_by_environment(self):
        with patch.dict(os.environ, {
            "OLLAMA_MODEL": "qwen3:1.7b",
            "OLLAMA_BASE_URL": "http://ollama:11434/",
            "OLLAMA_TIMEOUT_SECONDS": "42",
        }):
            router = MessageRouter()

        self.assertEqual(router.model, "qwen3:1.7b")
        self.assertEqual(router.base_url, "http://ollama:11434")
        self.assertEqual(router.timeout, 42)

    def classify_result(self, result):
        result = {
            "state_update_required": False,
            **result,
        }
        with patch.object(self.router, "_chat", return_value=result):
            return self.router.classify_message("Thanks!")

    def test_valid_decimal_confidence_is_accepted(self):
        result = self.classify_result({
            "category": "social_only",
            "confidence": 0.95,
            "response": "You're welcome!",
        })

        self.assertEqual(result["category"], "social_only")
        self.assertEqual(result["confidence"], 0.95)
        self.assertEqual(result["response"], "You're welcome!")

    def test_invalid_confidence_values_fall_back_to_uncertain(self):
        invalid_values = [
            True,
            False,
            "0.95",
            None,
            math.nan,
            math.inf,
            -0.01,
            1.01,
        ]

        for confidence in invalid_values:
            with self.subTest(confidence=repr(confidence)):
                result = self.classify_result({
                    "category": "social_only",
                    "confidence": confidence,
                    "response": "You're welcome!",
                })

                self.assertEqual(result["category"], "uncertain")
                self.assertEqual(result["confidence"], 0.0)
                self.assertIsNone(result["response"])

    def test_missing_confidence_falls_back_to_uncertain(self):
        result = self.classify_result({
            "category": "social_only",
            "response": "You're welcome!",
        })

        self.assertEqual(result["category"], "uncertain")

    def test_raw_diagnostics_redact_customer_facing_response(self):
        api_response = {
            "message": {
                "content": json.dumps({
                    "category": "social_only",
                    "confidence": 100,
                    "response": "private customer information",
                    "state_update_required": False,
                }),
            },
        }

        with patch(
            "app.services.message_router.urllib.request.urlopen",
            return_value=BytesIO(json.dumps(api_response).encode("utf-8")),
        ):
            with self.assertLogs(
                "app.services.message_router",
                level="DEBUG",
            ) as logs:
                result = self.router.classify_message("Thanks!")

        self.assertEqual(result["category"], "uncertain")
        self.assertIn('"confidence": 100', "\n".join(logs.output))
        self.assertIn("Parsed Ollama confidence", "\n".join(logs.output))
        self.assertNotIn("private customer information", "\n".join(logs.output))

    def test_prompt_schema_disables_qwen_thinking_and_bounds_confidence(self):
        api_response = {
            "message": {
                "content": json.dumps({
                    "category": "social_only",
                    "confidence": 0.95,
                    "response": "You're welcome!",
                    "state_update_required": False,
                }),
            },
        }

        def fake_urlopen(request, timeout):
            payload = json.loads(request.data)
            self.assertEqual(timeout, 17)
            self.assertFalse(payload["think"])
            confidence_schema = payload["format"]["properties"]["confidence"]
            self.assertEqual(confidence_schema["minimum"], 0.0)
            self.assertEqual(confidence_schema["maximum"], 1.0)
            self.assertIn(0.95, confidence_schema["enum"])
            self.assertIn(
                "state_update_required",
                payload["format"]["required"],
            )
            self.assertIn("not a percentage", payload["messages"][0]["content"])
            return BytesIO(json.dumps(api_response).encode("utf-8"))

        with patch(
            "app.services.message_router.urllib.request.urlopen",
            side_effect=fake_urlopen,
        ):
            result = self.router.classify_message("Thanks!")

        self.assertEqual(result["category"], "social_only")

    def test_malformed_and_unexpected_api_responses_fall_back(self):
        response_bodies = [
            b"not-json",
            json.dumps([]).encode("utf-8"),
            json.dumps({"message": []}).encode("utf-8"),
            json.dumps({"message": {"content": []}}).encode("utf-8"),
            json.dumps({
                "message": {"content": "[]"},
            }).encode("utf-8"),
        ]

        for body in response_bodies:
            with self.subTest(body=body):
                with patch(
                    "app.services.message_router.urllib.request.urlopen",
                    return_value=BytesIO(body),
                ):
                    result = self.router.classify_message("Thanks!")

                self.assertEqual(result["category"], "uncertain")
                self.assertIsNone(result["response"])

    def test_timeout_and_connection_failures_fall_back(self):
        failures = [
            TimeoutError("Ollama timed out"),
            URLError(ConnectionRefusedError("Ollama unavailable")),
        ]

        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                with patch(
                    "app.services.message_router.urllib.request.urlopen",
                    side_effect=failure,
                ) as urlopen:
                    result = self.router.classify_message("Thanks!")

                self.assertEqual(result["category"], "uncertain")
                self.assertEqual(result["confidence"], 0.0)
                self.assertIsNone(result["response"])
                self.assertEqual(
                    urlopen.call_args.kwargs["timeout"],
                    17,
                )


if __name__ == "__main__":
    unittest.main()
