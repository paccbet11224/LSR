"""Cancellation-safe boundaries for controlled blocking operations."""

import asyncio
from collections.abc import Callable
from typing import Any


async def drain[T](task: asyncio.Task[T]) -> T:
    """Join managed cleanup even if its owner receives repeated cancellation requests."""
    while True:
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            if task.done():
                return task.result()


async def run_blocking[T](
    callback: Callable[..., T],
    *args: Any,
    on_cancel: Callable[[T], None] | None = None,
    **kwargs: Any,
) -> T:
    task = asyncio.create_task(asyncio.to_thread(callback, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        try:
            result = await drain(task)
        except Exception:
            pass  # The worker is joined; cancellation remains the public outcome.
        else:
            if on_cancel is not None:
                await drain(asyncio.create_task(asyncio.to_thread(on_cancel, result)))
        raise
