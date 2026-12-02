"""Lifecycle, recovery and collaboration requirements checked during the second audit."""

import asyncio
import json
import sqlite3
from dataclasses import replace
from importlib.resources import files

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.errors import Conflict
from lsr.models import IncomingMessage, LLMResponse
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import Store, get_run, get_session, save_session, transition

from .helpers import call, context, results, status


async def test_artifact_idempotency_does_not_reread_deleted_source_file(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("artifact retry")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, session, run)
        app.workspace.write(session.workspace_id, "source.txt", "immutable")
        args = s.ArtifactWrite(name="snapshot", file_path="source.txt")
        first = await app.rpc.artifact_write(ctx, args)
        app.workspace.resolve(session.workspace_id, "source.txt").unlink()
        assert await app.rpc.artifact_write(ctx, args) == first


async def test_cancel_suspended_run_reactivates_session_and_drains_queue(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("suspended queue")
        first = await app.send(session.id, "first")

        def pause(db):
            transition(db, get_run(db, first.id), RunStatus.RUNNING)
            transition(db, get_run(db, first.id), RunStatus.SUSPENDED)
            stored = get_session(db, session.id)
            stored.status = "SUSPENDED"
            save_session(db, stored)

        await app.store.tx(pause)
        second = await app.send(session.id, "queued during pause")
        await app.coordinator.cancel(first.id)
        assert (await app.store.session(session.id)).status == "ACTIVE"
        app.coordinator.closing = False
        await app.coordinator.dispatch()
        await app.wait([second.id], timeout=3)
        assert (await app.store.run(second.id)).status == RunStatus.SUCCEEDED


async def test_cli_admin_does_not_consume_the_only_session_slot(settings):
    from lsr.channels.cli import administration_context

    settings.runtime.max_active_sessions = 1
    async with AgentRuntime(settings) as app:
        first = await administration_context(app)
        second = await administration_context(app)
        assert first.session_id == second.session_id
        run = await app.receive(IncomingMessage(content="hello"))
        await app.wait([run.id], timeout=3)
        assert (await app.store.run(run.id)).status == RunStatus.SUCCEEDED


async def test_control_context_contains_bounded_correlated_descriptors(settings):
    gate = asyncio.Event()

    async def blocked(request):
        await gate.wait()
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=blocked)) as app:
        first_input = IncomingMessage(content="previous requested work")
        first = await app.receive(first_input)
        second = await app.receive(IncomingMessage(content="how is the previous request?"))
        control = await app.store.session(second.session_id)
        assert control.context["recent_interactions"][0]["request_id"] == first_input.id
        assert control.context["recent_interactions"][0]["run_id"] == first.id
        assert len(control.context["session_descriptors"]) <= 12
        gate.set()
        await app.wait([first.id, second.id], timeout=3)


async def test_wait_checkpoint_records_its_persistent_condition(settings):
    gate = asyncio.Event()

    async def responder(request):
        if request.metadata["objective"] == "child":
            await gate.wait()
            return LLMResponse(content="child done")
        output = results(request)
        if not output:
            return call("session_spawn", title="child", objective="child")
        if len(output) == 1:
            return call("session_wait", run_ids=[output[0]["data"]["run_id"]])
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        waiting = await status(app, run.id, {RunStatus.WAITING})
        snapshot = await app.store.query(
            "SELECT data FROM checkpoints WHERE id=?", (waiting.checkpoint_id,)
        )
        assert json.loads(snapshot[0]["data"])["wait_condition_id"] == run.id
        gate.set()
        await app.wait([run.id], timeout=3)


async def test_migration_upgrades_v1_and_preserves_existing_data(settings):
    database = settings.storage.database_path
    with sqlite3.connect(database) as db:
        db.executescript(
            files("lsr.storage").joinpath("migrations/001_initial.sql").read_text("utf-8")
        )
        db.execute("INSERT INTO idempotency VALUES ('old','key','{}')")
    store = Store(database)
    await store.open()
    try:
        assert (await store.query("SELECT MAX(version) AS v FROM schema_version"))[0]["v"] == 3
        assert await store.query("SELECT * FROM idempotency WHERE scope='old'")
        assert await store.query("SELECT * FROM sqlite_master WHERE name='run_dependencies'")
        assert await store.query("SELECT * FROM sqlite_master WHERE name='tools_run_status'")
    finally:
        await store.close()


async def test_future_schema_is_rejected_without_initializing_tables(settings):
    database = settings.storage.database_path
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE schema_version(version INTEGER PRIMARY KEY)")
        db.execute("INSERT INTO schema_version VALUES (999)")
    with pytest.raises(Conflict):
        await Store(database).open()
    with sqlite3.connect(database) as db:
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='agents'").fetchone()


async def test_provider_close_failure_still_releases_database_and_lease(settings):
    class BrokenClose(MockProvider):
        async def close(self):
            raise RuntimeError("close failed")

    with pytest.raises(RuntimeError, match="close failed"):
        async with AgentRuntime(settings, provider=BrokenClose()):
            pass
    async with AgentRuntime(settings) as app:
        assert app.accepting


async def test_mutating_rpc_rejects_cancelled_runtime_caller(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("cancel guard")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        with pytest.raises(Conflict):
            await app.rpc.session_spawn(
                replace(context(app, session, run), enforce_active=True),
                s.Spawn(title="no", objective="no"),
            )


async def test_waiting_for_llm_capacity_does_not_count_as_a_provider_call(settings):
    gate, entered = asyncio.Event(), asyncio.Event()

    async def responder(request):
        entered.set()
        await gate.wait()
        return LLMResponse(content="done")

    settings.runtime.max_concurrent_llm_calls = 1
    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        a, b = await app.create_session("a"), await app.create_session("b")
        first = await app.send(a.id, "go")
        await entered.wait()
        second = await app.send(b.id, "go")
        await status(app, second.id, {RunStatus.RUNNING})
        await app.coordinator.cancel(second.id)
        assert (await app.store.run(second.id)).usage.llm_calls == 0
        gate.set()
        await app.wait([first.id], timeout=3)


async def test_parent_completion_exposes_unfinished_child_status(settings):
    gate = asyncio.Event()

    async def responder(request):
        if request.metadata["objective"] == "child":
            await gate.wait()
            return LLMResponse(content="child done")
        if not results(request):
            return call("session_spawn", title="child", objective="child")
        return LLMResponse(content="delegated work remains active")

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        parent = await app.store.run(run.id)
        assert len(parent.child_runs) == 1 and parent.child_runs[0]["status"] in {
            "RUNNING",
            "QUEUED",
        }
        gate.set()
        await app.wait([parent.child_runs[0]["run_id"]], timeout=3)


async def test_resume_rpc_replay_returns_ack_without_resuming_twice(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("resume")
        run = await app.send(session.id, "go")
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.RUNNING))
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.SUSPENDED))
        ctx = context(app, session, run)
        first = await app.rpc.session_resume(ctx, s.RunID(run_id=run.id))
        second = await app.rpc.session_resume(ctx, s.RunID(run_id=run.id))
        assert first == second and (await app.store.run(run.id)).attempt == 2
