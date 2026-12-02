"""Behavioral checks for independent optimization switches, beyond profile metadata."""

import asyncio

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.errors import Conflict, PermissionDenied
from lsr.models import LLMResponse
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, save_run

from .helpers import context, status


async def parent(app):
    session = await app.create_session("parent")
    run = await app.send(session.id, "go")
    await status(app, run.id, {RunStatus.RUNNING})
    return session, run, context(app, session, run)


@pytest.mark.parametrize("enabled", [False, True])
async def test_eager_flag_controls_spawn_start_before_parent_next_round(settings, enabled):
    settings.feature_flags = {"eager_dispatch": enabled}
    child_started = asyncio.Event()

    async def respond(request):
        if request.metadata["objective"] == "parent":
            await asyncio.Event().wait()
        child_started.set()
        return LLMResponse(content="child")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        _, _, ctx = await parent(app)
        child = await app.rpc.session_spawn(ctx, s.Spawn(objective="child"))
        if enabled:
            async with asyncio.timeout(2):
                await child_started.wait()
        else:
            assert (await app.store.run(child["run_id"])).status == "QUEUED"
            assert not child_started.is_set()
            await app.coordinator.dispatch()  # the next explicit dispatch boundary
            async with asyncio.timeout(2):
                await child_started.wait()


@pytest.mark.parametrize("flag", ["batch_spawn", "dependency_dispatch"])
async def test_disabled_admission_flags_reject_rpc_without_partial_creation(settings, flag):
    settings.feature_flags = {flag: False}
    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        _, root, ctx = await parent(app)
        with pytest.raises(Conflict):
            if flag == "batch_spawn":
                await app.rpc.session_spawn_batch(
                    ctx, s.SpawnBatch(items=[s.Spawn(client_ref="c", objective="child")])
                )
            else:
                await app.rpc.session_spawn(ctx, s.Spawn(objective="child", depends_on=[root.id]))
        assert len(await app.store.query("SELECT * FROM sessions")) == 1
        assert not await app.store.query("SELECT * FROM budget_reservations")


@pytest.mark.parametrize("enabled", [False, True])
async def test_skill_flag_changes_real_provider_context(settings, enabled):
    settings.feature_flags = {"parallelism_skill": enabled}
    provider = MockProvider()
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("direct")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
        assert (
            "Parallel where beneficial." in provider.requests[0].messages[0]["content"]
        ) == enabled


@pytest.mark.parametrize("enabled", [False, True])
async def test_direct_collaboration_flag_changes_child_rpc_messaging(settings, enabled):
    settings.feature_flags = {"direct_session_collaboration": enabled}
    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        _, _, ctx = await parent(app)
        a = await app.rpc.session_spawn(ctx, s.Spawn(objective="a", idempotency_key="a"))
        b = await app.rpc.session_spawn(ctx, s.Spawn(objective="b", idempotency_key="b"))
        caller = context(
            app, await app.store.session(a["session_id"]), await app.store.run(a["run_id"])
        )
        args = s.Send(session_id=b["session_id"], message="follow up")
        if enabled:
            queued = await app.rpc.session_send(caller, args)
            assert (await app.store.run(queued["run_id"])).parent_run_id == a["run_id"]
        else:
            with pytest.raises(PermissionDenied):
                await app.rpc.session_send(caller, args)


@pytest.mark.parametrize("enabled", [False, True])
async def test_priority_flag_changes_actual_dispatch_order(settings, enabled):
    settings.feature_flags = {"priority_scheduling": enabled}
    settings.runtime.max_concurrent_runs = 1
    order = []

    def respond(request):
        order.append(request.metadata["objective"])
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        app.coordinator.closing = True
        a, b = await app.create_session("background"), await app.create_session("interactive")
        runs = [await app.send(s.id, "go") for s in [a, b]]

        def set_priorities(db):
            for item, priority in zip(runs, ["background", "interactive"], strict=True):
                run = get_run(db, item.id)
                run.priority_hint = priority
                save_run(db, run)

        await app.store.tx(set_priorities)
        app.coordinator.closing = False
        await app.coordinator.dispatch()
        await app.wait([r.id for r in runs], timeout=2)
        assert order == (
            ["interactive", "background"] if enabled else ["background", "interactive"]
        )
