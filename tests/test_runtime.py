import asyncio
import json

import pytest

from lsr import AgentRuntime, Budget, RunStatus, SessionStatus
from lsr.errors import Conflict
from lsr.models import IncomingMessage, LLMResponse, Usage
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, transition

from .helpers import call, context, status


async def test_direct_no_unnecessary_delegation(settings):
    provider = MockProvider([LLMResponse(content="4")])
    async with AgentRuntime(settings, provider=provider) as app:
        run = await app.receive(IncomingMessage(content="2+2?"))
        await app.wait([run.id], timeout=3)
        complete = await app.store.run(run.id)
        assert complete.status == RunStatus.SUCCEEDED
        assert complete.result == "4"
        assert complete.usage.llm_calls == 1 and complete.usage.tool_calls == 0
        assert len(await app.store.query("SELECT * FROM sessions")) == 1
        assert len(await app.store.query("SELECT * FROM checkpoints")) > 0


async def test_same_session_sequential_runs_exclude_queued_input(settings):
    entered, release = asyncio.Event(), asyncio.Event()
    queued_input = "QUEUED_INPUT_PRIVATE_MARKER"

    async def responder(request):
        entered.set()
        await release.wait()
        users = [m["content"] for m in request.messages if m["role"] == "user"]
        return LLMResponse(content=users[-1])

    provider = MockProvider(responder=responder)
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("isolation")
        first = await app.send(session.id, "first")
        await entered.wait()
        second = await app.send(session.id, queued_input)
        assert (await app.store.run(second.id)).status == RunStatus.QUEUED
        inspected = await app.rpc.session_inspect(
            context(app, session, first), s.Inspect(session_id=session.id)
        )
        assert inspected["active_run"]["id"] == first.id
        assert not any(queued_input in json.dumps(m) for m in provider.requests[0].messages)
        release.set()
        await app.wait([first.id, second.id], timeout=3)
        assert provider.max_active == 1
        assert (await app.store.run(second.id)).result == queued_input
        assert (await app.store.session(session.id)).status == SessionStatus.ACTIVE


@pytest.mark.parametrize(
    "failure,code", [(RuntimeError("sensitive"), "execution_error"), (TimeoutError(), "timeout")]
)
async def test_provider_failure(settings, failure, code):
    async with AgentRuntime(settings, provider=MockProvider([failure])) as app:
        session = await app.create_session("failure")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        final = await app.store.run(run.id)
        assert final.status == RunStatus.FAILED and final.error["code"] == code


async def test_deadline_and_cancellation(settings):
    settings.budget.timeout_seconds = 0.08
    provider = MockProvider(delay=0.5)
    async with AgentRuntime(settings, provider=provider) as app:
        one = await app.create_session("timeout")
        run = await app.send(one.id, "go")
        await app.wait([run.id], timeout=3)
        assert (await app.store.run(run.id)).error["code"] == "timeout"
        settings.budget.timeout_seconds = 5
        two = await app.create_session("cancel")
        cancelled = await app.send(two.id, "go")
        await status(app, cancelled.id, {RunStatus.RUNNING})
        await app.coordinator.cancel(cancelled.id)
        await app.coordinator.cancel(cancelled.id)
        assert (await app.store.run(cancelled.id)).status == RunStatus.CANCELLED


@pytest.mark.parametrize(
    "dimension,value",
    [("max_steps", 1), ("max_llm_calls", 1), ("max_tool_calls", 0), ("max_total_tokens", 1)],
)
async def test_budgets(settings, dimension, value):
    setattr(settings.budget, dimension, value)
    provider = MockProvider(responder=lambda request: call("file_exists", path="x"))
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("budget")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        final = await app.store.run(run.id)
        assert final.status == RunStatus.FAILED and final.error["code"] == "budget_exhausted"


async def test_actual_usage_accounted_when_exceeds_cap(settings):
    response = LLMResponse(
        content="x", usage=Usage(input_tokens=300000, output_tokens=1, total_tokens=300001)
    )
    async with AgentRuntime(settings, provider=MockProvider([response])) as app:
        session = await app.create_session("actual")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        final = await app.store.run(run.id)
        assert final.error["code"] == "budget_exhausted"
        assert final.usage.input_tokens == 300000


async def test_transition_validation_and_atomic_events(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("states")
        run = await app.send(session.id, "go")
        with pytest.raises(Conflict):
            await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.SUCCEEDED))
        assert (await app.store.run(run.id)).status == RunStatus.QUEUED
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.RUNNING))
        events = await app.events.read()
        assert events[-1]["type"] == "run.started"


async def test_spawn_idempotence_permissions_parent_and_archive(settings):
    async with AgentRuntime(settings) as app:
        parent = await app.create_session("parent")
        run = await app.send(parent.id, "parent")
        await app.wait([run.id], timeout=3)
        ctx = context(app, parent, run)
        args = s.Spawn(title="child", objective="do work", start=False, idempotency_key="once")
        child = await app.rpc.session_spawn(ctx, args)
        duplicate = await app.rpc.session_spawn(context(app, parent, run), args)
        assert child == duplicate
        stored = await app.store.session(child["session_id"])
        assert stored.parent_session_id == parent.id
        found = await app.rpc.session_list(ctx, s.SessionList(query="work", kinds=["child"]))
        assert len(found["sessions"]) == 1
        await app.rpc.session_archive(ctx, s.SessionID(session_id=stored.id))
        assert (await app.store.session(stored.id)).status == SessionStatus.ARCHIVED
        with pytest.raises(Conflict):
            await app.send(stored.id, "no")


async def test_suspend_resume_safe_checkpoint(settings):
    entered, release = asyncio.Event(), asyncio.Event()

    async def responder(request):
        if not any(m["role"] == "tool" for m in request.messages):
            entered.set()
            await release.wait()
            return call("file_exists", path="x")
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        session = await app.create_session("suspend")
        run = await app.send(session.id, "go")
        await entered.wait()
        acknowledgement = await app.coordinator.suspend(run.id)
        assert acknowledgement["suspend_requested"] and acknowledgement["status"] == "RUNNING"
        release.set()
        await status(app, run.id, {RunStatus.SUSPENDED})
        assert (await app.store.session(session.id)).status == SessionStatus.SUSPENDED
        # Let the suspended driver finish before resuming.
        if run.id in app.coordinator.tasks:
            await app.coordinator.tasks[run.id]
        await app.coordinator.resume(run.id)
        await app.wait([run.id], timeout=3)
        assert (await app.store.run(run.id)).status == RunStatus.SUCCEEDED


async def test_send_idempotence_and_dynamic_correction(settings):
    async with AgentRuntime(settings) as app:
        source = await app.create_session("control")
        source_run = await app.send(source.id, "hello")
        await app.wait([source_run.id], timeout=3)
        target = await app.create_session("existing task")
        ctx = context(app, source, source_run)
        args = s.Send(session_id=target.id, message="new requirement", idempotency_key="update")
        first = await app.rpc.session_send(ctx, args)
        second = await app.rpc.session_send(context(app, source, source_run), args)
        assert first == second
        await app.wait([first["run_id"]], timeout=3)
        assert "new requirement" in (await app.store.run(first["run_id"])).result


async def test_busy_main_creates_control_session_and_correlates(settings):
    gate = asyncio.Event()
    provider = MockProvider(responder=lambda request: gate.wait())

    # A proper asynchronous responder lets us hold just the first request.
    async def responder(request):
        await gate.wait()
        return LLMResponse(content="done")

    provider.responder = responder
    async with AgentRuntime(settings, provider=provider) as app:
        incoming = IncomingMessage(content="first")
        first = await app.receive(incoming)
        second_input = IncomingMessage(content="independent second")
        second = await app.receive(second_input)
        assert first.session_id != second.session_id
        assert (await app.store.session(second.session_id)).kind == "control"
        assert second.correlation_id == second_input.id
        assert (await app.receive(incoming)).id == first.id
        gate.set()
        await app.wait([first.id, second.id], timeout=3)


@pytest.mark.parametrize(
    "field,value",
    [
        ("max_steps", 0),
        ("max_total_tokens", -1),
        ("timeout_seconds", 0),
        ("max_child_sessions", -1),
    ],
)
def test_invalid_budgets(field, value):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Budget(**{field: value})
