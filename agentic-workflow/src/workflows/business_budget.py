"""One budget owner, with cancellable adapters and injectable time for verification."""

import asyncio
import random
import time
from collections import Counter
from collections.abc import Awaitable, Callable

from src.contracts.business import Attempt


class ProcessingFailure(Exception):
    def __init__(self, code: str, stage: str, retryable: bool = False):
        super().__init__(code)
        self.code = code
        self.stage = stage
        self.retryable = retryable
        self.attempts = ()


class TransientError(Exception):
    def __init__(self, kind: str, retry_after: float = 0):
        if kind not in {"connection", "timeout", "rate_limit", "server"}:
            raise ValueError("Unsupported transient category")
        self.kind = kind
        self.retry_after = retry_after


class Budget:
    def __init__(
        self,
        clock=time.monotonic,
        sleep=asyncio.sleep,
        jitter=lambda: random.uniform(0, 0.25),
        attempt_factory=Attempt,
    ):
        self.attempt_factory = attempt_factory
        self.clock = clock
        self.sleep = sleep
        self.jitter = jitter
        self.deadline = clock() + 180
        self.attempts: list[Attempt] = []
        self.live_attempts = 0
        self.provider_limit = 6
        self.operations = set()
        self.counts = Counter()

    def remaining(self, stage: str) -> float:
        left = self.deadline - self.clock()
        if left <= 0:
            raise ProcessingFailure("deadline_exhausted", stage)
        return left

    async def local(self, stage, operation):
        try:
            async with asyncio.timeout(self.remaining(stage)):
                result = await operation()
        except TimeoutError as exc:
            raise ProcessingFailure("deadline_exhausted", stage) from exc
        self.remaining(stage)
        return result

    def reserve_live_attempt(self):
        """Count v3 calls without relabeling legacy credential-free ledgers."""
        self.remaining("match")
        if len(self.attempts) + self.live_attempts >= self.provider_limit:
            raise ProcessingFailure("provider_budget_exhausted", "match")
        self.live_attempts += 1

    async def call(self, stage: str, operation: Callable[[float], Awaitable], validate):
        self.remaining(stage)
        if stage in self.operations:
            raise ProcessingFailure("operation_already_used", stage)
        self.operations.add(stage)
        for number in (1, 2):
            timeout = min(30.0, self.remaining(stage))
            if len(self.attempts) + self.live_attempts >= self.provider_limit:
                raise ProcessingFailure("provider_budget_exhausted", stage)
            self.counts[stage] += 1
            index = len(self.attempts)
            self.attempts.append(
                self.attempt_factory(
                    stage=stage,
                    number=number,
                    timeout_seconds=float(timeout),
                    outcome="started",
                )
            )
            error = None
            try:
                async with asyncio.timeout(timeout):
                    response = await operation(timeout)
                self.remaining(stage)
                result = validate(response)
            except (TimeoutError, TransientError) as exc:
                error = (
                    exc
                    if isinstance(exc, TransientError)
                    else TransientError("timeout")
                )
                outcome = error.kind
            except ProcessingFailure:
                self.attempts[index] = self.attempts[index].model_copy(
                    update={"outcome": "deadline_exhausted"}
                )
                raise
            except Exception as exc:
                self.attempts[index] = self.attempts[index].model_copy(
                    update={"outcome": "invalid_response"}
                )
                raise ProcessingFailure("invalid_response", stage) from exc
            else:
                self.attempts[index] = self.attempts[index].model_copy(
                    update={"outcome": "completed"}
                )
                return result
            self.attempts[index] = self.attempts[index].model_copy(
                update={"outcome": outcome}
            )
            self.remaining(stage)
            if number == 2:
                raise ProcessingFailure("provider_unavailable", stage, True)
            delay = max(1 + max(0, min(0.25, self.jitter())), error.retry_after)
            if delay >= self.remaining(stage):
                raise ProcessingFailure("retry_wait_exceeds_deadline", stage, True)
            await self.local(stage, lambda delay=delay: self.sleep(delay))
        raise AssertionError("Unreachable")
