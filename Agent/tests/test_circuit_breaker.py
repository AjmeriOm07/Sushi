import unittest

from app.services.circuit_breaker import (
    CircuitBreaker,
    CircuitOpenError,
    ToolCallLoopGuard,
)
from app.agent.conversation import TrackedLLM
from app.memory.usage import create_usage_tracker


class FakeClock:

    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


def fail_with_runtime_error():
    raise RuntimeError("offline")


def fail_with_permission_error():
    raise PermissionError("denied")


class CircuitBreakerTests(unittest.TestCase):

    def test_opens_after_consecutive_failures_and_recovers_after_cooldown(self):
        clock = FakeClock()
        breaker = CircuitBreaker(
            failure_threshold=2,
            recovery_timeout=10,
            clock=clock,
        )

        for _ in range(2):
            with self.assertRaises(RuntimeError):
                breaker.call(fail_with_runtime_error)

        self.assertEqual(breaker.state, "open")
        self.assertTrue(breaker.is_open)

        with self.assertRaises(CircuitOpenError):
            breaker.call(lambda: "should not run")

        clock.now = 10
        self.assertEqual(breaker.call(lambda: "recovered"), "recovered")
        self.assertEqual(breaker.state, "closed")
        self.assertEqual(breaker.failure_count, 0)

    def test_success_resets_consecutive_failure_count(self):
        breaker = CircuitBreaker(failure_threshold=2)

        with self.assertRaises(RuntimeError):
            breaker.call(fail_with_runtime_error)

        self.assertEqual(breaker.call(lambda: "ok"), "ok")
        self.assertEqual(breaker.failure_count, 0)
        self.assertEqual(breaker.state, "closed")

    def test_expected_policy_rejection_does_not_open_circuit(self):
        breaker = CircuitBreaker(failure_threshold=1)

        with self.assertRaises(PermissionError):
            breaker.call(
                fail_with_permission_error,
                exclude_exceptions=(PermissionError,),
            )

        self.assertEqual(breaker.failure_count, 0)
        self.assertEqual(breaker.state, "closed")


class ToolCallLoopGuardTests(unittest.TestCase):

    def test_identical_calls_are_rejected_even_with_different_json_key_order(self):
        guard = ToolCallLoopGuard()

        self.assertTrue(guard.register(
            "get_product",
            '{"product_id":"p1","include_price":true}',
        ))
        self.assertFalse(guard.register(
            "get_product",
            '{"include_price": true, "product_id": "p1"}',
        ))
        self.assertTrue(guard.register(
            "get_product",
            '{"product_id":"p2","include_price":true}',
        ))

    def test_identical_malformed_arguments_are_rejected(self):
        guard = ToolCallLoopGuard()

        self.assertTrue(guard.register("get_product", "{malformed"))
        self.assertFalse(guard.register("get_product", "{malformed"))


class TrackedLLMCircuitBreakerTests(unittest.TestCase):

    def test_open_circuit_prevents_repeated_llm_api_calls(self):
        class FailingLLM:

            def __init__(self):
                self.calls = 0

            def generate(self, messages, **kwargs):
                self.calls += 1
                raise RuntimeError("provider unavailable")

        llm = FailingLLM()
        tracked_llm = TrackedLLM(
            llm,
            create_usage_tracker(),
            circuit_breaker=CircuitBreaker(failure_threshold=1),
        )

        with self.assertRaises(RuntimeError):
            tracked_llm.generate([])

        with self.assertRaises(CircuitOpenError):
            tracked_llm.generate([])

        self.assertEqual(llm.calls, 1)


if __name__ == "__main__":
    unittest.main()
