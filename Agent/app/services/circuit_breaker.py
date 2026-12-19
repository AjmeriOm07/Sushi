import hashlib
import json
import time
from threading import Lock


class CircuitOpenError(RuntimeError):
    """Raised when a dependency is temporarily blocked by its circuit."""


class CircuitBreaker:

    def __init__(
        self,
        failure_threshold=3,
        recovery_timeout=30,
        clock=time.monotonic,
    ):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if recovery_timeout <= 0:
            raise ValueError("recovery_timeout must be positive")

        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock
        self._state = "closed"
        self._failure_count = 0
        self._opened_at = None
        self._probe_in_flight = False
        self._lock = Lock()

    @property
    def state(self):
        with self._lock:
            return self._state

    @property
    def failure_count(self):
        with self._lock:
            return self._failure_count

    @property
    def is_open(self):
        with self._lock:
            return (
                self._state == "open"
                and self._clock() - self._opened_at < self.recovery_timeout
            )

    def call(self, operation, *args, exclude_exceptions=(), **kwargs):
        self._before_call()
        try:
            result = operation(*args, **kwargs)
        except BaseException as error:
            self._record_exception(error, exclude_exceptions)
            raise

        self._record_success()
        return result

    async def call_async(
        self,
        operation,
        *args,
        exclude_exceptions=(),
        **kwargs,
    ):
        self._before_call()
        try:
            result = await operation(*args, **kwargs)
        except BaseException as error:
            self._record_exception(error, exclude_exceptions)
            raise

        self._record_success()
        return result

    def _before_call(self):
        with self._lock:
            if self._state == "open":
                if self._clock() - self._opened_at < self.recovery_timeout:
                    raise CircuitOpenError(
                        "Dependency circuit is open; retry after cooldown."
                    )

                self._state = "half_open"
                self._probe_in_flight = False

            if self._state == "half_open":
                if self._probe_in_flight:
                    raise CircuitOpenError(
                        "Dependency circuit recovery probe is in progress."
                    )
                self._probe_in_flight = True

    def _record_exception(self, error, exclude_exceptions):
        if isinstance(error, exclude_exceptions) or not isinstance(
            error,
            Exception,
        ):
            with self._lock:
                if self._state == "half_open":
                    self._probe_in_flight = False
            return

        with self._lock:
            self._failure_count += 1
            if (
                self._state == "half_open"
                or self._failure_count >= self.failure_threshold
            ):
                self._state = "open"
                self._opened_at = self._clock()
                self._probe_in_flight = False

    def _record_success(self):
        with self._lock:
            self._state = "closed"
            self._failure_count = 0
            self._opened_at = None
            self._probe_in_flight = False


class ToolCallLoopGuard:

    def __init__(self, max_rounds=5):
        if max_rounds < 1:
            raise ValueError("max_rounds must be at least 1")

        self.max_rounds = max_rounds
        self._seen_calls = set()

    def register(self, tool_name, arguments):
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                pass

        serialized = json.dumps(
            arguments,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        signature = hashlib.sha256(
            f"{tool_name}\0{serialized}".encode("utf-8")
        ).digest()

        if signature in self._seen_calls:
            return False

        self._seen_calls.add(signature)
        return True
