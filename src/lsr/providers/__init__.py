"""A small provider protocol and concrete mock / HTTP implementations."""

from typing import Protocol

from lsr.models import LLMRequest, LLMResponse


class LLMProvider(Protocol):
    async def generate(self, request: LLMRequest) -> LLMResponse: ...

    async def close(self) -> None: ...
