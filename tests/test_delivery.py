import asyncio

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.config import Settings
from lsr.models import IncomingMessage, LLMResponse, ToolCall
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s

from .helpers import context


async def test_output_outbox_survives_restart_and_requires_ack(settings):
    async with AgentRuntime(settings) as app:
        incoming = IncomingMessage(content="deliver later")
        run = await app.receive(incoming)
        await app.wait([run.id], timeout=3)
        outputs = await app.pending_outputs()
        assert len(outputs) == 1 and outputs[0].correlation_id == incoming.id
    async with AgentRuntime(settings) as restarted:
        outputs = await restarted.pending_outputs()
        assert len(outputs) == 1 and outputs[0].run_id == run.id
        await restarted.acknowledge_output(run.id)
        assert not await restarted.pending_outputs()


async def test_budget_error_from_parallel_tool_batch_is_structured(settings):
    settings.budget.max_tool_calls = 1
    provider = MockProvider(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(name="file_exists", arguments={"path": str(i)}) for i in range(3)
                ]
            )
        ]
    )
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("batch")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        final = await app.store.run(run.id)
        assert final.status == RunStatus.FAILED and final.error["code"] == "budget_exhausted"


async def test_active_session_queue_and_child_count_caps(settings):
    settings.runtime.max_active_sessions = 1
    settings.runtime.max_queued_runs = 1
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("only")
        from lsr.errors import BudgetExceeded

        with pytest.raises(BudgetExceeded):
            await app.create_session("overflow")
        await app.send(session.id, "queued")
        with pytest.raises(BudgetExceeded):
            await app.send(session.id, "overflow")


async def test_multiple_event_subscribers_replay_ordered_durable_events(settings):
    async with AgentRuntime(settings) as app:
        first = app.events.stream()
        second = app.events.stream()
        one, two = asyncio.create_task(anext(first)), asyncio.create_task(anext(second))
        await app.create_session("event")
        event1, event2 = await asyncio.wait_for(asyncio.gather(one, two), 3)
        assert event1["id"] == event2["id"] and event1["sequence"] == event2["sequence"]
        await first.aclose()
        await second.aclose()


async def test_memory_private_session_scope_and_delete_permission(settings):
    async with AgentRuntime(settings) as app:
        one = await app.create_session("one")
        two = await app.create_session("two", permissions={"memory:read"})
        a, b = await app.send(one.id, "go"), await app.send(two.id, "go")
        await app.wait([a.id, b.id], timeout=3)
        memory = await app.rpc.memory_write(
            context(app, one, a),
            s.MemoryWrite(key="private", content="value", scope="session:" + one.id),
        )
        for name, args in [
            ("memory_read", {"memory_id": memory["memory_id"]}),
            ("memory_delete", {"memory_id": memory["memory_id"]}),
        ]:
            result = await app.registry.execute(name, args, context(app, two, b))
            assert result["error"]["code"] == "permission_denied"


def test_config_example_and_reject_unknown_settings():
    settings = Settings.load("config.example.toml")
    assert settings.llm.provider == "mock"
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings.model_validate({"runtime": {"max_concurrent_runs": 0}})
    with pytest.raises(ValidationError):
        Settings.model_validate({"llm": {"api_key": "must-not-store-secrets"}})


async def test_repeated_demo_in_same_session_uses_new_run_trajectory(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("DEMO_PARALLEL")
        for _ in range(2):
            run = await app.send(session.id, "DEMO_PARALLEL")
            await app.wait([run.id], timeout=4)
            completed = await app.store.run(run.id)
            assert (
                completed.status == RunStatus.SUCCEEDED
                and completed.usage.child_sessions_created == 3
            )
