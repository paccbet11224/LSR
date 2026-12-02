"""Run with: python examples/direct_execution.py"""

import asyncio

from lsr import AgentRuntime


async def main():
    async with AgentRuntime() as app:
        session = await app.create_session("Answer a simple question")
        run = await app.send(session.id, "What is 2+2? (Mock demonstration)")
        await app.wait([run.id])
        final = await app.store.run(run.id)
        print(final.status, final.result)


if __name__ == "__main__":
    asyncio.run(main())
