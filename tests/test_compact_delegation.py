import asyncio

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.context import estimate
from lsr.errors import BudgetExceeded, Conflict, PermissionDenied
from lsr.models import LLMResponse
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, transition

from .helpers import call, context, results, status


def test_compact_objective_guidance_does_not_reject_existing_valid_handoffs():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        s.DelegatedTask(objective="x" * 20001)
    assert len(s.DelegatedTask(objective="x" * 1600).objective) == 1600
    assert len(s.Spawn(objective="x" * 1600).objective) == 1600


@pytest.mark.parametrize("capacity", [1, 3])
async def test_delegate_joins_without_holding_worker_or_control_capacity(settings, capacity):
    settings.runtime.max_concurrent_runs = capacity
    seen = {}

    def respond(request):
        data = results(request)
        if request.metadata["objective"] == "parent":
            if not data:
                return call(
                    "session_delegate", items=[{"objective": "child-a"}, {"objective": "child-b"}]
                )
            seen["joined"] = data[-1]["data"]["results"]
            return LLMResponse(content="parent done")
        if not data:
            return call("session_inspect", session_id=request.metadata["session_id"])
        return LLMResponse(content="child done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        root = await app.task_api.submit("parent")
        outcome = await app.task_api.wait(root.id, timeout=3)
        assert outcome["succeeded"] and len(outcome["runs"]) == 3
        assert len(seen["joined"]["completed_runs"]) == 2
        parent = await app.store.run(root.id)
        assert parent.usage.llm_calls == 2 and parent.usage.tool_calls == 1
        assert not await app.store.query("SELECT * FROM wait_conditions")


async def test_compact_context_reduces_schema_and_leaf_guidance_without_removing_legacy_rpc(
    settings,
):
    settings.runtime.max_session_depth = 1
    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        parent = await app.create_session("parent")
        root = await app.send(parent.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        request = await app.context.build(root, 300)
        names = {t["function"]["name"] for t in request.tools}
        assert "session_delegate" in names and not names & {"session_spawn", "session_spawn_batch"}
        assert estimate(request.tools) < estimate(app.registry.schemas(parent.tool_permissions))
        child = await app.rpc.session_spawn(context(app, parent, root), s.Spawn(objective="child"))
        child_request = await app.context.build(await app.store.run(child["run_id"]), 300)
        assert "### Purpose" in request.messages[0]["content"]
        assert "### Purpose" not in child_request.messages[0]["content"]
        assert "Solve only your assigned task" in child_request.messages[0]["content"]


async def test_delegate_atomicity_idempotency_and_disabled_policy(settings):
    settings.runtime.max_child_sessions_per_session = 1
    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        parent = await app.create_session("parent")
        root = await app.send(parent.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        ctx = context(app, parent, root)
        with pytest.raises(BudgetExceeded):
            await app.rpc.session_delegate(
                ctx, s.Delegate(items=[s.DelegatedTask(objective=x) for x in "ab"], wait=False)
            )
        assert len(await app.store.query("SELECT * FROM sessions")) == 1
        ctx = context(app, parent, root)
        args = s.Delegate(items=[s.DelegatedTask(objective="child")], wait=False)
        first = await app.rpc.session_delegate(ctx, args)
        assert first == await app.rpc.session_delegate(ctx, args)
        assert len(await app.store.query("SELECT * FROM sessions")) == 2
        with pytest.raises(Conflict):
            await app.rpc.session_delegate(ctx, args.model_copy(update={"wait": True}))
        app.features.compact_delegation = False
        with pytest.raises(PermissionDenied):
            await app.rpc.session_delegate(context(app, parent, root), args)


@pytest.mark.parametrize("tool_budget", [1, 120])
async def test_delegate_wait_snapshot_and_created_children_survive_commit_gap(
    settings, tool_budget
):
    settings.budget.max_tool_calls = tool_budget
    boundary, child_gate = asyncio.Event(), asyncio.Event()
    recorded = {}

    async def respond(request):
        if request.metadata["objective"] == "child":
            await child_gate.wait()
            return LLMResponse(content="child")
        data = results(request)
        if not data:
            return call("session_delegate", items=[{"objective": "child"}], timeout_seconds=0)
        recorded["replayed"] = data[-1]
        return LLMResponse(content="done")

    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    original = app.registry.execute

    async def gap(name, args, ctx):
        value = await original(name, args, ctx)
        if name == "session_delegate":
            recorded["original"] = value
            boundary.set()
            await asyncio.Event().wait()
        return value

    app.registry.execute = gap
    async with app:
        root = await app.task_api.submit("parent")
        await asyncio.wait_for(boundary.wait(), 3)
        child = (await app.task_api.inspect(root.id))[1]
    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    app.coordinator.closing = True
    async with app:
        await app.store.tx(lambda db: transition(db, get_run(db, child.id), RunStatus.RUNNING))
        await app.finish(child.id, RunStatus.SUCCEEDED, result="finished offline")
        app.coordinator.closing = False
        await app.coordinator.dispatch()
        assert (await app.task_api.wait(root.id, timeout=3))["succeeded"]
        assert recorded["replayed"] == recorded["original"]
        assert len(await app.task_api.inspect(root.id)) == 2
        assert not await app.store.query("SELECT * FROM wait_conditions")
