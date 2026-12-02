from typing import Protocol

from lsr.models import IncomingMessage, OutgoingMessage


class Channel(Protocol):
    async def receive(self) -> IncomingMessage | None: ...

    async def send(self, message: OutgoingMessage) -> None: ...

    async def publish_event(self, event: dict) -> None: ...
