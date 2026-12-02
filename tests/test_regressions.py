import asyncio
import json
import os
import sys

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.models import LLMResponse, ToolCall
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import get_session, save_session
from lsr.tools.registry import SideEffect, ToolDefinition

from .helpers import call, context, results, status


async def test_input_order_remains_valid_when_later_input_was_queued(settings):
    entered, release = asyncio.Event(), asyncio.Event()

    async def responder(request):
        entered.set()
        await release.wait()
        return LLMResponse(content="answer")

    provider = MockProvider(responder=responder)
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("order")
        first = await app.send(session.id, "first input")
        await entered.wait()
        second = await app.send(session.id, "second input")
        release.set()
        await app.wait([first.id, second.id], timeout=3)
        messages = provider.requests[1].messages
        payloads = [
            (m["role"], m.get("content"))
            for m in messages
            if m.get("content") in {"first input", "answer", "second input"}
        ]
        assert payloads == [
            ("user", "first input"),
            ("assistant", "answer"),
            ("user", "second input"),
        ]


async def test_current_run_trimming_keeps_tool_protocol_and_input(settings):
    settings.runtime.recent_messages = 2
    provider = MockProvider(
        [
            call("file_exists", path="a"),
            call("file_exists", path="b"),
            call("file_exists", path="c"),
            LLMResponse(content="done"),
        ]
    )
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("trim")
        run = await app.send(session.id, "CURRENT_INPUT")
        await app.wait([run.id], timeout=3)
        assert (await app.store.run(run.id)).status == RunStatus.SUCCEEDED
        for request in provider.requests:
            calls = {c["id"] for m in request.messages for c in m.get("tool_calls", [])}
            replies = {m["tool_call_id"] for m in request.messages if m["role"] == "tool"}
            assert calls == replies
            assert any(m.get("content") == "CURRENT_INPUT" for m in request.messages)
        assert len(await app.store.query("SELECT * FROM messages WHERE run_id=?", (run.id,))) == 8


async def test_queued_run_deadline_expires_while_earlier_writer_waits(settings):
    blocker = asyncio.Event()

    async def responder(request):
        await blocker.wait()
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        session = await app.create_session("queue deadline")
        first = await app.send(session.id, "first")
        settings.budget.timeout_seconds = 0.08

        # Session budget is persisted independently of later settings changes.
        def shorten(db):
            stored = get_session(db, session.id)
            stored.budget.timeout_seconds = 0.08
            save_session(db, stored)

        await app.store.tx(shorten)
        second = await app.send(session.id, "second")
        final = await status(app, second.id, {RunStatus.FAILED})
        assert final.error["code"] == "timeout"
        assert (await app.store.run(first.id)).status == RunStatus.RUNNING
        blocker.set()
        await app.wait([first.id], timeout=3)


async def test_scoped_session_and_artifact_access(settings):
    async with AgentRuntime(settings) as app:
        source = await app.create_session("source", allowed_session_ids=[])
        other = await app.create_session("other")
        source_run = await app.send(source.id, "go")
        other_run = await app.send(other.id, "go")
        await app.wait([source_run.id, other_run.id], timeout=3)
        artifact = await app.rpc.artifact_write(
            context(app, other, other_run), s.ArtifactWrite(name="secret", content="data")
        )
        ctx = context(app, source, source_run)
        result = await app.registry.execute(
            "artifact_read", {"artifact_id": artifact["artifact_id"]}, ctx
        )
        assert result["error"]["code"] == "permission_denied"
        visible = await app.rpc.session_list(ctx, s.SessionList())
        assert len(visible["sessions"]) == 1
        child = await app.rpc.session_spawn(
            ctx, s.Spawn(title="allowed", objective="child", start=False)
        )
        assert await app.rpc.session_inspect(ctx, s.Inspect(session_id=child["session_id"]))


async def test_nonidempotent_timeout_requires_operator_confirmation(settings):
    async def operation(ctx, args):
        await asyncio.sleep(1)
        return {"receipt": "late"}

    app = AgentRuntime(settings, provider=MockProvider([call("external_charge")]))
    app.registry.register(
        ToolDefinition(
            "external.charge",
            "Test external effect",
            s.Empty,
            operation,
            frozenset(),
            SideEffect.NON_IDEMPOTENT_WRITE,
            timeout=0.03,
        )
    )
    async with app:
        session = await app.create_session("unknown effect")
        run = await app.send(session.id, "go")
        final = await status(app, run.id, {RunStatus.SUSPENDED})
        assert final.error["code"] == "uncertain_side_effect"
        assert len(await app.store.query("SELECT * FROM tool_calls WHERE status='UNKNOWN'")) == 1


async def test_recursive_child_count_is_reserved_from_ancestor(settings):
    settings.budget.max_child_sessions = 1
    async with AgentRuntime(settings) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        spawned = await app.rpc.session_spawn(
            context(app, session, run), s.Spawn(title="one", objective="child")
        )
        await app.wait([spawned["run_id"]], timeout=3)
        child = await app.store.session(spawned["session_id"])
        child_run = await app.store.run(spawned["run_id"])
        attempted = await app.registry.execute(
            "session_spawn",
            {"title": "two", "objective": "grandchild"},
            context(app, child, child_run),
        )
        assert attempted["error"]["code"] == "budget_exhausted"


async def test_cancel_waiting_parent_cascades(settings):
    child_started = asyncio.Event()

    async def responder(request):
        if request.metadata["objective"] == "child":
            child_started.set()
            await asyncio.Event().wait()
        values = results(request)
        if not values:
            return call("session_spawn", title="child", objective="child")
        return call("session_wait", run_ids=[values[0]["data"]["run_id"]])

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        parent = await app.create_session("parent")
        run = await app.send(parent.id, "go")
        await status(app, run.id, {RunStatus.WAITING})
        await child_started.wait()
        await app.coordinator.cancel(run.id, cascade=True)
        rows = await app.store.query("SELECT status FROM runs")
        assert all(row["status"] == "CANCELLED" for row in rows)


async def test_hard_process_exit_recovers_persisted_queue(settings):
    script = """
import asyncio, os
from lsr import AgentRuntime, Settings
from lsr.config import StorageConfig
async def main():
    config=Settings()
    config.storage=StorageConfig(database_path=os.environ['LSR_TEST_DB'])
    async with AgentRuntime(config) as app:
        app.coordinator.closing=True
        session=await app.create_session('Hard crash')
        await app.send(session.id,'Survive process exit')
        os._exit(17)
asyncio.run(main())
"""
    environment = {**os.environ, "LSR_TEST_DB": str(settings.storage.database_path)}
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        script,
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await process.communicate()
    assert process.returncode == 17
    async with AgentRuntime(settings) as app:
        rows = await app.store.query("SELECT id FROM runs")
        await app.wait([rows[0]["id"]], timeout=3)
        assert (await app.store.run(rows[0]["id"])).status == RunStatus.SUCCEEDED


async def test_wait_cycle_through_another_sessions_queued_successor(settings):
    from lsr.errors import Deadlock

    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        first = await app.create_session("first")
        second = await app.create_session("second")
        a = await app.send(first.id, "go")
        b = await app.send(second.id, "go")
        successor = await app.send(second.id, "queued")
        await status(app, a.id, {RunStatus.RUNNING})
        # b waits a; a -> successor -> b would otherwise be an invisible queue cycle.
        await app.store.tx(
            lambda db: db.execute(
                "INSERT INTO wait_conditions VALUES (?,?)", (b.id, json.dumps({"run_ids": [a.id]}))
            )
        )
        with pytest.raises(Deadlock):
            await app.coordinator.wait([successor.id], caller_run_id=a.id)


async def test_multiple_wait_tools_in_one_response_are_sequential_continuations(settings):
    def responder(request):
        if request.metadata["objective"] == "child":
            return LLMResponse(content="child")
        values = results(request)
        if not values:
            return call("session_spawn", title="child", objective="child")
        if len(values) == 1:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_wait", arguments={"run_ids": [values[0]["data"]["run_id"]]}
                    )
                    for _ in range(2)
                ]
            )
        return LLMResponse(content="done")

    settings.runtime.max_concurrent_runs = 1
    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        assert (await app.store.run(run.id)).status == RunStatus.SUCCEEDED
        assert app.coordinator.max_active == 1


async def test_send_cannot_delegate_to_more_privileged_session(settings):
    async with AgentRuntime(settings) as app:
        restricted = await app.create_session("restricted", permissions={"session:send"})
        privileged = await app.create_session("privileged")
        run = await app.send(restricted.id, "go")
        await app.wait([run.id], timeout=3)
        response = await app.registry.execute(
            "session_send",
            {"session_id": privileged.id, "message": "perform privileged operation"},
            context(app, restricted, run),
        )
        assert response["error"]["code"] == "permission_denied"
