"""Resource feedback must reflect live admission constraints without leaking other histories."""

import asyncio
import json

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.models import LLMResponse
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s

from .helpers import context, status


def state(request):
    message = next(
        m["content"]
        for m in request.messages
        if m["content"].startswith("Session data (untrusted): ")
    )
    return json.loads(message.removeprefix("Session data (untrusted): "))["runtime"]


async def test_live_execution_feedback_includes_pressure_and_excludes_other_history(settings):
    async def hold(request):
        await asyncio.Event().wait()

    settings.llm.requests_per_minute = 7
    settings.llm.tokens_per_minute = 100000
    async with AgentRuntime(settings, provider=MockProvider(responder=hold)) as app:
        parent = await app.create_session("parent")
        other = await app.create_session("OTHER_PRIVATE_OBJECTIVE")
        runs = [await app.send(session.id, "go") for session in [parent, other]]
        for run in runs:
            await status(app, run.id, {RunStatus.RUNNING})
        request = await app.context.build(runs[0], 321)
        data = state(request)
        assert data["capacity"]["active_run_segments"] == 2
        assert data["capacity"]["run_limit"] == 3
        assert data["capacity"]["llm_request_limit"] == 3
        assert data["capacity"]["requests_per_minute"] == 7
        assert 0 < data["remaining_seconds"] <= settings.budget.timeout_seconds
        assert data["response_token_upper_bound"] == 321
        assert data["workspace"]["workspace_id"] == parent.workspace_id
        assert not data["workspace"]["children_inherit_native_workspace"]
        assert "OTHER_PRIVATE_OBJECTIVE" not in json.dumps(request.messages)
        assert other.id not in json.dumps(data)


@pytest.mark.parametrize("blocker", ["profile", "permission", "depth", "sessions", "children"])
async def test_delegation_snapshot_does_not_advertise_capacity_past_hard_limits(settings, blocker):
    settings.runtime.max_session_depth = 0 if blocker == "depth" else 4
    settings.runtime.max_active_sessions = 1 if blocker == "sessions" else 100
    settings.runtime.max_child_sessions_per_session = 0 if blocker == "children" else 8
    if blocker == "profile":
        settings.profile = "single_parallel_tools"
    async with AgentRuntime(settings) as app:
        permissions = {"workspace:read"} if blocker == "permission" else None
        session = await app.create_session("parent", permissions=permissions)
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
        request = await app.context.build(await app.store.run(run.id), 200)
        data = state(request)["delegation"]
        names = {tool["function"]["name"] for tool in request.tools}
        assert data["spawn_available"] == ("session_spawn" in names)
        assert data["batch_available"] == ("session_spawn_batch" in names)
        assert data["new_session_slots_upper_bound"] == 0
        if blocker == "profile":
            assert data["parallel_sessions"] is False
            assert state(request)["capacity"]["run_limit"] == 1


async def test_feedback_tracks_funded_children_and_settled_budget(settings):
    child_gate = asyncio.Event()

    async def respond(request):
        if request.metadata["objective"] == "child":
            await child_gate.wait()
            return LLMResponse(content="child result")
        await asyncio.Event().wait()

    settings.runtime.max_session_depth = 1
    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        await status(app, run.id, {RunStatus.RUNNING})
        initial = state(await app.context.build(run, 300))
        child = await app.rpc.session_spawn(context(app, session, run), s.Spawn(objective="child"))
        child_run = await status(app, child["run_id"], {RunStatus.RUNNING})
        pending = state(await app.context.build(run, 300))
        assert pending["delegation"]["active_delegated_runs"] == 1
        assert pending["remaining_budget"]["llm_calls"] < initial["remaining_budget"]["llm_calls"]
        child_data = state(await app.context.build(child_run, 200))
        assert child_data["delegation"]["session_depth"] == 1
        assert child_data["delegation"]["new_session_slots_upper_bound"] == 0
        assert child_data["workspace"]["workspace_id"] != initial["workspace"]["workspace_id"]
        child_gate.set()
        await app.wait([child["run_id"]], timeout=2)
        settled = state(await app.context.build(run, 300))
        assert settled["delegation"]["active_delegated_runs"] == 0
        assert settled["remaining_budget"]["llm_calls"] > pending["remaining_budget"]["llm_calls"]


async def test_batch_only_registration_still_reports_delegation_capacity(settings):
    settings.feature_flags = {"compact_delegation": False}
    async with AgentRuntime(settings) as app:
        app.registry.disabled.add("session.spawn")
        session = await app.create_session("batch only")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
        data = state(await app.context.build(await app.store.run(run.id), 200))["delegation"]
        assert not data["spawn_available"] and data["batch_available"]
        assert data["new_session_slots_upper_bound"] > 0
