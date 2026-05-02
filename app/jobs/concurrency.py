from __future__ import annotations

import asyncio

from aiolimiter import AsyncLimiter

from app.config import settings


class ConcurrencyController:
    """Limits concurrent LLM API calls using semaphore + rate limiter.

    Two-dimensional rate control:
    - asyncio.Semaphore: caps max concurrent in-flight requests (prevents connection exhaustion)
    - aiolimiter.AsyncLimiter: caps requests per second (prevents 429 rate-limit errors)

    Usage:
        controller = ConcurrencyController()
        result = await controller.run_with_limit(some_coroutine())
    """

    def __init__(
        self,
        max_concurrent: int | None = None,
        max_rate: float | None = None,
    ) -> None:
        semaphore_limit = max_concurrent if max_concurrent is not None else settings.batch_concurrency
        rate_limit = max_rate if max_rate is not None else settings.batch_rate_limit

        if semaphore_limit < 1:
            raise ValueError(
                f"batch_concurrency must be >= 1, got {semaphore_limit}. "
                f"Set BATCH_CONCURRENCY env var to a positive integer."
            )
        if rate_limit <= 0:
            raise ValueError(
                f"batch_rate_limit must be > 0, got {rate_limit}. "
                f"Set BATCH_RATE_LIMIT env var to a positive number."
            )

        self._semaphore = asyncio.Semaphore(semaphore_limit)
        self._limiter = AsyncLimiter(max_rate=rate_limit, time_period=1)

    async def run_with_limit(self, coro):
        """Acquire both semaphore and rate limit, then await the coroutine."""
        async with self._semaphore:
            async with self._limiter:
                return await coro
