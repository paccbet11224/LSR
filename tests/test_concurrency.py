import asyncio
import json
import time

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.errors import Deadlock
from lsr.models import LLMResponse
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s

from .helpers import call, context, results, status


async def test_independent_sessions_concurrency_and_llm_limit(settings):
    settings.runtime.max_concurrent_runs = 3
    settings.runtime.max_concurrent_llm_calls = 2
    provider = MockProvider(delay=0.08)
    async with AgentRuntime(settings, provider=provider) as app:
        sessions = [await app.create_session(f"job {i}") for i in range(6)]
        runs = await asyncio.gather(*(app.send(item.id, item.objective) for item in sessions))
        await app.wait([run.id for run in runs], timeout=3)
        assert provider.max_active == 2
        assert app.coordinator.max_active <= 3
        assert all([(await app.store.run(run.id)).status == RunStatus.SUCCEEDED for run in runs])


async def test_parallel_three_child_integration(settings):
    provider = MockProvider(delay=0.1)
    async with AgentRuntime(settings, provider=provider) as app:
        parent = await app.create_session("DEMO_PARALLEL")
        run = await app.send(parent.id, "DEMO_PARALLEL")
        await app.wait([run.id], timeout=4)
        final = await app.store.run(run.id)
        assert final.status == RunStatus.SUCCEEDED
        assert final.usage.child_sessions_created == 3
        assert len(await app.store.query("SELECT * FROM artifacts")) == 3
        assert provider.max_active >= 2
        assert (
            len(await app.store.query("SELECT * FROM tool_calls WHERE name='artifact_read'")) == 3
        )
        assert not await app.store.query("SELECT * FROM wait_conditions")
        assert not await app.store.query("SELECT * FROM budget_reservations WHERE settled=0")


def parent_child_responder(request):
    if request.metadata["objective"].startswith("child"):
        return LLMResponse(content="child done")
    records = results(request)
    if not records:
        return call("session_spawn", title="child", objective="child", kind="child")
    if len(records) == 1:
        return call("session_wait", run_ids=[records[0]["data"]["run_id"]])
    return LLMResponse(content="parent done")


async def test_all_parents_waiting_release_all_worker_capacity(settings):
    settings.runtime.max_concurrent_runs = 3
    provider = MockProvider(responder=parent_child_responder, delay=0.015)
    async with AgentRuntime(settings, provider=provider) as app:
        parents = [await app.create_session(f"parent {i}") for i in range(3)]
        runs = await asyncio.gather(*(app.send(parent.id, "go") for parent in parents))
        result = await app.wait([run.id for run in runs], timeout=4)
        assert not result["pending_runs"] and not result["failed_runs"]
        assert len(await app.store.query("SELECT * FROM sessions WHERE parent_id IS NOT NULL")) == 3
        assert app.coordinator.max_active <= 3


async def test_one_worker_can_wait_for_children(settings):
    settings.runtime.max_concurrent_runs = 1
    settings.runtime.max_concurrent_tool_calls = 1
    async with AgentRuntime(
        settings, provider=MockProvider(responder=parent_child_responder)
    ) as app:
        parent = await app.create_session("parent")
        run = await app.send(parent.id, "go")
        result = await app.wait([run.id], timeout=3)
        assert not result["pending_runs"] and not result["failed_runs"]


async def test_wait_any_timeout_and_no_target_cancellation(settings):
    async def responder(request):
        await asyncio.sleep(0.02 if request.metadata["objective"] == "fast" else 0.2)
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        sessions = [await app.create_session(name) for name in ["fast", "slow"]]
        runs = [await app.send(item.id, "go") for item in sessions]
        start = time.perf_counter()
        any_result = await app.wait([run.id for run in runs], "any", timeout=1)
        assert len(any_result["completed_runs"]) == 1
        timeout = await app.wait([runs[1].id], timeout=0.01)
        assert timeout["timed_out"] and timeout["pending_runs"]
        assert (await app.store.run(runs[1].id)).status != RunStatus.CANCELLED
        await app.wait([run.id for run in runs], timeout=2)
        assert time.perf_counter() - start < 1


async def test_wait_self_same_session_ancestor_and_graph_cycles(settings):
    provider = MockProvider(delay=1)
    async with AgentRuntime(settings, provider=provider) as app:
        parent = await app.create_session("parent")
        run = await app.send(parent.id, "go")
        queued = await app.send(parent.id, "later")
        await status(app, run.id, {RunStatus.RUNNING})
        for target in [run.id, queued.id]:
            with pytest.raises(Deadlock):
                await app.coordinator.wait([target], caller_run_id=run.id)
        child_data = await app.rpc.session_spawn(
            context(app, parent, run), s.Spawn(title="child", objective="child")
        )
        child_run = child_data["run_id"]
        await status(app, child_run, {RunStatus.RUNNING})
        with pytest.raises(Deadlock):
            await app.coordinator.wait([run.id], caller_run_id=child_run)
        other = await app.create_session("other")
        other_run = await app.send(other.id, "go")
        # Persist the reverse edge, then validate adding this edge would form a cycle.
        await app.store.tx(
            lambda db: db.execute(
                "INSERT INTO wait_conditions VALUES (?,?)",
                (other_run.id, json.dumps({"run_ids": [run.id]})),
            )
        )
        with pytest.raises(Deadlock):
            await app.coordinator.wait([other_run.id], caller_run_id=run.id)


async def test_concurrent_cancel_and_archive_busy(settings):
    async with AgentRuntime(settings, provider=MockProvider(delay=0.5)) as app:
        session = await app.create_session("cancel")
        run = await app.send(session.id, "go")
        await status(app, run.id, {RunStatus.RUNNING})
        result = await app.registry.execute(
            "session_archive", {"session_id": session.id}, context(app, session, run)
        )
        assert not result["ok"] and result["error"]["code"] == "conflict"
        await asyncio.gather(*(app.coordinator.cancel(run.id) for _ in range(5)))
        assert (await app.store.run(run.id)).status == RunStatus.CANCELLED
