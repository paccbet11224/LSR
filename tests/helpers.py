import asyncio
import json

from lsr.models import LLMResponse, ToolCall, uid
from lsr.tools.registry import ToolContext


def call(name, **arguments):
    return LLMResponse(tool_calls=[ToolCall(name=name, arguments=arguments)])


def results(request):
    last_input = max(i for i, msg in enumerate(request.messages) if msg["role"] == "user")
    return [
        json.loads(msg["content"]) for msg in request.messages[last_input:] if msg["role"] == "tool"
    ]


def context(app, session, run, call_id=None):
    return ToolContext(
        session.agent_id,
        session.id,
        run.id,
        call_id or uid(),
        frozenset(session.tool_permissions),
        run.correlation_id,
    )


async def status(app, run_id, wanted):
    async with asyncio.timeout(4):
        while True:
            app.events.changed.clear()
            run = await app.store.run(run_id)
            if run.status in wanted:
                return run
            await app.events.changed.wait()
