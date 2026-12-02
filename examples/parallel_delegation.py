"""The mock model emits spawn -> wait -> artifact.read -> final; the runtime does not plan."""

import asyncio

from lsr import AgentRuntime
from lsr.providers.mock import MockProvider


async def main():
    async with AgentRuntime(provider=MockProvider(delay=0.1)) as app:
        parent = await app.create_session("DEMO_PARALLEL")
        run = await app.send(parent.id, "DEMO_PARALLEL")
        report = await app.wait([run.id], timeout=30)
        print(report)
        print("Maximum active runs:", app.coordinator.max_active)
        print("Maximum concurrent mock requests:", app.provider.max_active)


if __name__ == "__main__":
    asyncio.run(main())
