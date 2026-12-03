"""In-process background runner for generation and document-processing jobs.

MVP choice (D-11): bounded concurrency + timeouts inside the API process. Job
state is persisted in PostgreSQL, so a queue/worker can replace this class
without changing the API contract. Jobs interrupted by a restart are marked
failed (retryable) on startup.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


class BackgroundRunner:
    def __init__(self, max_concurrency: int) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._tasks: set[asyncio.Task[None]] = set()

    def submit(self, name: str, job: Callable[[], Awaitable[None]]) -> None:
        async def wrapped() -> None:
            async with self._semaphore:
                try:
                    await job()
                except asyncio.CancelledError:
                    raise
                except Exception:
                    # Jobs record their own failure state; this is a last-resort guard.
                    logger.exception("background_job_crashed", extra={"job": name})

        task = asyncio.create_task(wrapped(), name=name)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @property
    def active(self) -> int:
        return len(self._tasks)

    async def drain(self) -> None:
        """Wait for all submitted jobs (used by tests and graceful shutdown)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def shutdown(self, grace_seconds: float = 5.0) -> None:
        if not self._tasks:
            return
        _, pending = await asyncio.wait(list(self._tasks), timeout=grace_seconds)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
