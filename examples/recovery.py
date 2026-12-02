"""Persist queued work, close runtime, and recover it in a fresh runtime instance."""

import asyncio

from lsr import AgentRuntime


async def main():
    async with AgentRuntime() as app:
        app.coordinator.closing = True  # Demonstrate a persisted queue before admission.
        session = await app.create_session("Recovery demonstration")
        run = await app.send(session.id, "Continue after restart")
        print("Persisted:", run.id, run.status)
    async with AgentRuntime() as app:
        print(await app.wait([run.id]))


if __name__ == "__main__":
    asyncio.run(main())
