"""Independent submissions share identity, not conversation history."""

import asyncio

from lsr import AgentRuntime
from lsr.providers.mock import MockProvider


async def main():
    async with AgentRuntime(provider=MockProvider(delay=0.1)) as app:
        sessions = [await app.create_session(f"Independent task {i}") for i in range(3)]
        runs = await asyncio.gather(
            *(app.send(session.id, session.objective) for session in sessions)
        )
        print(await app.wait([run.id for run in runs]))


if __name__ == "__main__":
    asyncio.run(main())
