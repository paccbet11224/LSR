"""Durable ordered events plus best-effort in-process wakeups and safe JSON logs."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator

from lsr.storage import Store


class EventBus:
    def __init__(self, store: Store):
        self.store = store
        self.changed = asyncio.Event()
        self.closed = False
        self.logger = logging.getLogger("lsr.events")
        self.logged_sequence = 0
        self.subscribers: set[asyncio.Event] = set()
        self.log_lock = asyncio.Lock()

    def notify(self) -> None:
        self.changed.set()
        for subscriber in self.subscribers:
            subscriber.set()

    async def read(self, after: int = 0, limit: int = 200) -> list[dict]:
        rows = await self.store.query(
            "SELECT * FROM events WHERE sequence>? ORDER BY sequence LIMIT ?", (after, limit)
        )
        for row in rows:
            row["payload"] = json.loads(row["payload"])
        return rows

    async def stream(self, after: int = 0) -> AsyncIterator[dict]:
        wake = asyncio.Event()
        self.subscribers.add(wake)
        try:
            while not self.closed:
                wake.clear()
                rows = await self.read(after)
                if rows:
                    for row in rows:
                        after = row["sequence"]
                        yield row
                else:
                    await wake.wait()
        finally:
            self.subscribers.discard(wake)

    async def flush_logs(self) -> None:
        async with self.log_lock:
            while rows := await self.read(self.logged_sequence):
                for row in rows:
                    self.logged_sequence = row["sequence"]
                    self.logger.info(
                        json.dumps(
                            {
                                **row,
                                "event_type": row["type"],
                                "tool_name": row["payload"].get("tool_name"),
                            },
                            ensure_ascii=False,
                        )
                    )

    async def log_events(self) -> None:
        async for row in self.stream(self.logged_sequence):
            if row["sequence"] > self.logged_sequence:
                await self.flush_logs()
