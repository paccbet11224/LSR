"""Adversarial V2 specification audit: crash windows and shared resource admission."""

import asyncio
from dataclasses import replace

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.errors import BudgetExceeded, Conflict, PermissionDenied, ValidationError
from lsr.models import LLMResponse, ToolCall, Usage
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, transition
from lsr.tools.registry import SideEffect, ToolDefinition
from lsr.tracing import analyze

from .helpers import call, context, results, status


@pytest.mark.parametrize("arguments", ['{"objective":', "not json", "null"])
async def test_bad_historical_spawn_arguments_cannot_block_restart(settings, arguments):
    provider = MockProvider(
        [
            LLMResponse(tool_calls=[ToolCall(name="session_spawn", arguments=arguments)]),
            LLMResponse(content="recovered from invalid arguments"),
        ]
    )
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("invalid tool call")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
    async with AgentRuntime(settings) as app:
        assert (await app.store.run(run.id)).status == "SUCCEEDED"


@pytest.mark.parametrize("tool_budget", [2, 120])
async def test_wait_result_survives_crash_before_tool_result_commit(settings, tool_budget):
    settings.budget.max_tool_calls = tool_budget
    boundary, child_block = asyncio.Event(), asyncio.Event()
    recorded = {}

    async def respond(request):
        if request.metadata["objective"] == "child":
            await child_block.wait()
            return LLMResponse(content="child")
        data = results(request)
        if not data:
            return call("session_spawn", objective="child")
        if len(data) == 1:
            return call("session_wait", run_ids=[data[0]["data"]["run_id"]], timeout_seconds=0)
        recorded["replayed"] = data[-1]
        return LLMResponse(content="done")

    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    original = app.registry.execute

    async def crash_gap(name, args, ctx):
        value = await original(name, args, ctx)
        if name == "session_wait":
            recorded["original"] = value
            boundary.set()
            await asyncio.Event().wait()
        return value

    app.registry.execute = crash_gap
    async with app:
        root = await app.task_api.submit("parent")
        await boundary.wait()
        child = (await app.task_api.inspect(root.id))[1]
    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    app.coordinator.closing = True
    async with app:
        await app.store.tx(lambda db: transition(db, get_run(db, child.id), RunStatus.RUNNING))
        await app.finish(child.id, RunStatus.SUCCEEDED, result="finished while parent offline")
        app.coordinator.closing = False
        await app.coordinator.dispatch()
        assert (await app.task_api.wait(root.id, timeout=3))["succeeded"]
        assert recorded["replayed"] == recorded["original"]
        assert not await app.store.query("SELECT * FROM wait_conditions")


async def test_unknown_parallel_write_during_wait_remains_resumable_after_restart(settings):
    entered, child_gate = asyncio.Event(), asyncio.Event()
    executions = 0

    async def effect(ctx, args):
        nonlocal executions
        executions += 1
        entered.set()
        await asyncio.Event().wait()

    async def respond(request):
        if request.metadata["objective"] == "child":
            await child_gate.wait()
            return LLMResponse(content="child")
        data = results(request)
        if not data:
            return call("session_spawn", objective="child")
        if len(data) == 1:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_wait", arguments={"run_ids": [data[0]["data"]["run_id"]]}
                    ),
                    ToolCall(name="audit_effect", arguments={}),
                ]
            )
        return LLMResponse(content="done")

    def register(app):
        app.registry.register(
            ToolDefinition(
                "audit.effect",
                "uncertain effect",
                s.Empty,
                effect,
                frozenset(),
                SideEffect.NON_IDEMPOTENT_WRITE,
                True,
                resource_access={"external": "write"},
            )
        )

    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    register(app)
    async with app:
        root = await app.task_api.submit("parent")
        await entered.wait()
        await status(app, root.id, {RunStatus.WAITING})
    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    register(app)
    async with app:
        assert (await app.store.run(root.id)).status == "SUSPENDED"
        unknown = await app.store.query("SELECT id FROM tool_calls WHERE status='UNKNOWN'")
        assert len(unknown) == 1
        await app.resolve_tool(unknown[0]["id"], confirmed_result={"receipt": "verified"})
        child_gate.set()
        await app.coordinator.resume(root.id)
        assert (await app.task_api.wait(root.id, timeout=3))["succeeded"]
        assert executions == 1


async def test_atomic_scope_cancel_closes_concurrent_delegation_admission(settings):
    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        session = await app.create_session("parent")
        root = await app.send(session.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        ctx = replace(context(app, session, root), enforce_active=True)
        await app.rpc.session_spawn(ctx, s.Spawn(objective="first child"))
        reached_dispatch, release_dispatch = asyncio.Event(), asyncio.Event()
        dispatch = app.coordinator.dispatch

        async def intercepted():
            reached_dispatch.set()
            await release_dispatch.wait()
            await dispatch()

        app.coordinator.dispatch = intercepted
        cancelling = asyncio.create_task(app.task_api.cancel(root.id))
        await reached_dispatch.wait()
        try:
            await app.store.tx(
                lambda db: app.rpc.spawn_in_transaction(db, ctx, s.Spawn(objective="racing child"))
            )
        except Conflict:
            pass
        finally:
            release_dispatch.set()
        await cancelling
        assert all(
            r.status in {"SUCCEEDED", "FAILED", "CANCELLED"}
            for r in await app.task_api.inspect(root.id)
        )


async def test_tpm_wait_does_not_occupy_llm_execution_capacity(settings):
    settings.runtime.max_concurrent_llm_calls = 1
    settings.runtime.output_tokens = 128
    settings.feature_flags = {"parallelism_skill": False}
    settings.llm.tokens_per_minute = 12000
    settings.llm.rate_window_seconds = 5
    small_done, big_admitting = asyncio.Event(), asyncio.Event()

    async def respond(request):
        if request.metadata["objective"] == "small":
            small_done.set()
        return LLMResponse(
            content="ok",
            usage=Usage(
                input_tokens=10000 if request.metadata["objective"] == "seed" else 1,
                output_tokens=1,
                total_tokens=10001 if request.metadata["objective"] == "seed" else 2,
            ),
        )

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        seed = await app.create_session("seed")
        a = await app.send(seed.id, "go")
        await app.wait([a.id], timeout=2)
        admit = app.gateway.admit

        async def intercepted(request, *args, **kwargs):
            if request.metadata["objective"] == "big":
                big_admitting.set()
            return await admit(request, *args, **kwargs)

        app.gateway.admit = intercepted
        big = await app.create_session("big")
        await app.send(big.id, "go")
        await big_admitting.wait()
        small = await app.create_session("small", permissions=set())
        await app.send(small.id, "go")
        async with asyncio.timeout(1):
            await small_done.wait()


async def test_invalid_input_does_not_leak_agent_or_session_capacity(settings, tmp_path):
    settings.runtime.max_file_bytes = 4
    source = tmp_path / "too-large.txt"
    source.write_bytes(b"excess")
    async with AgentRuntime(settings) as app:
        before = len(await app.store.query("SELECT * FROM agents"))
        with pytest.raises(ValidationError):
            await app.task_api.submit("input", [source])
        assert not await app.store.query("SELECT * FROM sessions")
        assert len(await app.store.query("SELECT * FROM agents")) == before


def test_trace_durations_use_monotonic_time_despite_wall_clock_jump():
    events = [
        {
            "sequence": i,
            "run_id": "r",
            "type": kind,
            "timestamp": wall,
            "payload": {"process_id": 10, "monotonic": mono},
        }
        for i, (kind, wall, mono) in enumerate(
            [("run.started", 100, 10), ("run.succeeded", 90, 12)]
        )
    ]
    result = analyze(events, 1, 1)
    assert result["wall_seconds"] == 2
    assert result["run_slot_seconds"] == 2
    assert result["run_utilization"] == 1


async def test_reused_sessions_cannot_escape_delegation_depth(settings):
    settings.runtime.max_session_depth = 1
    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        root_session = await app.create_session("root")
        other = await app.create_session("existing root")
        root = await app.send(root_session.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        child = await app.rpc.session_spawn(
            context(app, root_session, root), s.Spawn(objective="child")
        )
        child_run = await app.store.run(child["run_id"])
        child_session = await app.store.session(child["session_id"])
        with pytest.raises(BudgetExceeded, match="depth"):
            await app.rpc.session_send(
                context(app, child_session, child_run),
                s.Send(session_id=other.id, message="recursive delegation"),
            )


async def test_session_limit_rejection_rolls_back_fresh_agent(settings):
    settings.runtime.max_active_sessions = 1
    async with AgentRuntime(settings) as app:
        await app.create_session("existing")
        before = len(await app.store.query("SELECT * FROM agents"))
        with pytest.raises(BudgetExceeded):
            await app.task_api.submit("cannot admit")
        assert len(await app.store.query("SELECT * FROM agents")) == before


async def test_spawn_checks_current_permissions_in_creation_transaction(settings):
    from lsr.storage import get_session, save_session

    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        session = await app.create_session("parent")
        root = await app.send(session.id, "go")
        ctx = context(app, session, root)

        def admission(db):
            caller = get_session(db, session.id)
            caller.tool_permissions.remove("session:spawn")
            save_session(db, caller)
            app.rpc.spawn_in_transaction(
                db, ctx, s.Spawn(objective="must reject revoked capability")
            )

        with pytest.raises(PermissionDenied):
            await app.store.tx(admission)
        assert len(await app.store.query("SELECT * FROM sessions")) == 1


async def test_pending_writer_prevents_later_readers_from_starving_it(settings):
    first_in, release_first, writer_in, release_writer = (asyncio.Event() for _ in range(4))
    order = []

    async def read(ctx, args):
        if args.path == "first":
            first_in.set()
            await release_first.wait()
        else:
            order.append("late reader")
        return {}

    async def write(ctx, args):
        order.append("writer")
        writer_in.set()
        await release_writer.wait()
        return {}

    async with AgentRuntime(settings) as app:
        session = await app.create_session("resource fairness")
        root = await app.send(session.id, "go")
        await app.wait([root.id])
        ctx = context(app, session, root)
        app.registry.register(
            ToolDefinition(
                "audit.read",
                "read",
                s.FilePath,
                read,
                frozenset(),
                concurrency_safe=True,
                resource_access={"shared": "read"},
            )
        )
        app.registry.register(
            ToolDefinition(
                "audit.write",
                "write",
                s.Empty,
                write,
                frozenset(),
                SideEffect.IDEMPOTENT_WRITE,
                True,
                resource_access={"shared": "write"},
            )
        )
        a = asyncio.create_task(app.registry.execute("audit.read", {"path": "first"}, ctx))
        await first_in.wait()
        b = asyncio.create_task(app.registry.execute("audit.write", {}, ctx))
        async with app.registry.resources:
            await app.registry.resources.wait_for(lambda: bool(app.registry.pending_claims))
        c = asyncio.create_task(app.registry.execute("audit.read", {"path": "late"}, ctx))
        release_first.set()
        await writer_in.wait()
        assert order == ["writer"]
        release_writer.set()
        assert all(r["ok"] for r in await asyncio.gather(a, b, c))
        assert order == ["writer", "late reader"]


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_tool_timeout_configuration_is_validated(timeout):
    from lsr.tools.registry import ToolRegistry

    async def handler(ctx, args):
        return {}

    with pytest.raises(ValidationError):
        ToolRegistry().register(
            ToolDefinition("bad", "invalid timeout", s.Empty, handler, frozenset(), timeout=timeout)
        )


async def test_cli_honors_config_profile_when_no_override(settings, tmp_path):
    import argparse
    import json

    from lsr.channels.headless import execute

    config = tmp_path / "config.toml"
    config.write_text('profile = "single_sequential"\n', encoding="utf-8")
    task = tmp_path / "task.txt"
    task.write_text("direct fixture", encoding="utf-8")
    args = argparse.Namespace(
        config=str(config),
        profile=None,
        mock=True,
        workspace=tmp_path / "cli",
        timeout=2,
        task_file=task,
        input=[],
        output=tmp_path / "result.json",
        trace=tmp_path / "trace.jsonl",
    )
    assert await execute(args) == 0
    assert json.loads(args.output.read_text(encoding="utf-8"))["profile"] == "single_sequential"


async def test_exported_artifact_preserves_hashed_bytes_on_windows(settings, tmp_path):
    import hashlib
    from pathlib import Path

    async with AgentRuntime(settings) as app:
        run = await app.task_api.submit("direct")
        await app.task_api.wait(run.id, timeout=2)
        session = await app.store.session(run.session_id)
        await app.rpc.artifact_write(
            context(app, session, run),
            s.ArtifactWrite(name="multiline.txt", content="first\nsecond\n"),
        )
        output = await app.task_api.export(
            run.id, tmp_path / "output.json", tmp_path / "trace.jsonl"
        )
        artifact = output["artifacts"][0]
        content = await asyncio.to_thread(Path(artifact["exported_path"]).read_bytes)
        assert hashlib.sha256(content).hexdigest() == artifact["content_hash"]


@pytest.mark.parametrize("capacity", [1, 3])
async def test_three_parents_children_wait_with_requested_capacities(settings, capacity):
    settings.runtime.max_concurrent_runs = capacity
    settings.runtime.max_concurrent_tool_calls = 1
    settings.feature_flags = {"priority_scheduling": False}
    arrived = 0
    all_parents_in_second_round = asyncio.Event()

    async def respond(request):
        nonlocal arrived
        if request.metadata["objective"] == "child":
            return LLMResponse(content="child complete")
        data = results(request)
        if not data:
            return call("session_spawn", objective="child")
        if len(data) == 1:
            arrived += 1
            if arrived == 3:
                all_parents_in_second_round.set()
            if capacity == 3:
                await all_parents_in_second_round.wait()
            return call("session_wait", run_ids=[data[0]["data"]["run_id"]])
        return LLMResponse(content="parent complete")

    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    async with app:
        parents = [await app.create_session("parent") for _ in range(3)]
        roots = [await app.send(session.id, "go") for session in parents]
        outcome = await app.wait([run.id for run in roots], timeout=4)
        assert not outcome["pending_runs"] and not outcome["failed_runs"]
        events = await app.store.query(
            "SELECT type FROM events WHERE type IN ('run.waiting','run.resumed')"
        )
        assert sum(row["type"] == "run.waiting" for row in events) == 3
        assert sum(row["type"] == "run.resumed" for row in events) == 3
        assert app.coordinator.max_active <= capacity
    assert app.coordinator.active == 0 and not app.registry.claims


async def test_reused_session_retains_its_own_budget_ceiling(settings):
    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        sender = await app.create_session("sender")
        target = await app.create_session("small session")
        from lsr.storage import get_session, save_session

        def bound(db):
            session = get_session(db, target.id)
            session.budget.max_llm_calls = 1
            session.budget.max_tool_calls = 0
            save_session(db, session)

        await app.store.tx(bound)
        parent = await app.send(sender.id, "go")
        await status(app, parent.id, {RunStatus.RUNNING})
        response = await app.rpc.session_send(
            context(app, sender, parent), s.Send(session_id=target.id, message="work")
        )
        delegated = await app.store.run(response["run_id"])
        assert delegated.budget.max_llm_calls == 1 and delegated.budget.max_tool_calls == 0


async def test_wall_clock_adjustment_cannot_break_run_completion(settings, monkeypatch):
    import lsr.storage as storage

    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("clock change")
        run = await app.send(session.id, "go")
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.RUNNING))
        before = storage.now()
        monkeypatch.setattr(storage, "now", lambda: before - 3600)
        await app.finish(run.id, RunStatus.SUCCEEDED, result="done")
        finished = await app.store.run(run.id)
        assert finished.status == "SUCCEEDED" and finished.usage.wall_time >= 0
