import asyncio
import logging
from typing import Callable, Any, Coroutine
from app.config import settings

logger = logging.getLogger(__name__)

class InProcessTaskQueue:
    """Lightweight asynchronous task runner for local dev and background processing."""

    @staticmethod
    def enqueue(coro_fn: Callable[..., Coroutine[Any, Any, Any]], *args: Any, **kwargs: Any):
        """Dispatches an async task to the event loop background."""
        task = asyncio.create_task(coro_fn(*args, **kwargs))
        task.add_done_callback(InProcessTaskQueue._task_done_callback)

    @staticmethod
    def _task_done_callback(task: asyncio.Task):
        try:
            exc = task.exception()
            if exc:
                logger.error(f"Background task failed with exception: {exc}", exc_info=exc)
        except asyncio.CancelledError:
            logger.warning("Background task was cancelled.")

task_queue = InProcessTaskQueue()
