"""V2 mechanisms: durable admission, dependencies, shared quotas and safe continuations."""

import asyncio
import json
import time
from dataclasses import replace

import pytest
from pydantic import ValidationError

from lsr import AgentRuntime, RunStatus, Settings
from lsr.errors import BudgetExceeded, Conflict, Deadlock, PermissionDenied
from lsr.models import LLMResponse, ToolCall, Usage
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.tools.registry import SideEffect, ToolDefinition

from .helpers import call, context, results, status


async def paused_parent(app):
    session = await app.create_session("parent")
    run = await app.send(session.id, "go")
    await status(app, run.id, {RunStatus.RUNNING})
    return session, run, context(app, session, run)


async def test_batch_atomic_idempotency_and_conflict(settings):
    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        parent, run, ctx = await paused_parent(app)
        args = s.SpawnBatch(
            items=[s.Spawn(client_ref=c, objective=c) for c in "abc"], idempotency_key="batch"
        )
        first = await app.rpc.session_spawn_batch(ctx, args)
        second = await app.rpc.session_spawn_batch(replace(ctx, call_id="other"), args)
        assert first == second and len(first["items"]) == 3
        assert len(await app.store.query("SELECT * FROM budget_reservations")) == 3
        with pytest.raises(Conflict):
            await app.rpc.session_spawn_batch(
                ctx,
                s.SpawnBatch(
                    items=[s.Spawn(client_ref="a", objective="changed")], idempotency_key="batch"
                ),
            )
        assert (await app.store.run(run.id)).usage.child_sessions_created == 3


@pytest.mark.parametrize("failure", ["permission", "limit", "cycle", "budget"])
async def test_batch_all_or_nothing(settings, failure):
    settings.runtime.max_concurrent_runs = 1
    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        parent, run, ctx = await paused_parent(app)
        items = [s.Spawn(client_ref="a", objective="a"), s.Spawn(client_ref="b", objective="b")]
        expected = Exception
        if failure == "permission":
            items[1].requested_tools = ["terminal:execute"]
            expected = PermissionDenied
        elif failure == "limit":
            app.settings.runtime.max_active_sessions = 2
            expected = BudgetExceeded
        elif failure == "cycle":
            items[0].depends_on, items[1].depends_on = ["b"], ["a"]
            expected = Deadlock
        else:
            items[1].budget = run.budget
            expected = BudgetExceeded
        with pytest.raises(expected):
            await app.rpc.session_spawn_batch(ctx, s.SpawnBatch(items=items))
        assert len(await app.store.query("SELECT * FROM sessions")) == 1
        assert not await app.store.query("SELECT * FROM budget_reservations")
        assert not await app.store.query("SELECT * FROM run_dependencies")
        assert (await app.store.run(run.id)).usage.child_sessions_created == 0


async def test_dependencies_start_before_unrelated_slow_work_and_inject_results(settings):
    gates = {name: asyncio.Event() for name in ["a", "c", "d"]}
    seen = {}

    async def respond(request):
        name = request.metadata["objective"]
        if name == "parent":
            await asyncio.Event().wait()
        seen[name] = request
        if name in gates:
            gates[name].set()
        if name == "c":
            await asyncio.Event().wait()
        return LLMResponse(content=name + " done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        _, _, ctx = await paused_parent(app)
        batch = await app.rpc.session_spawn_batch(
            ctx,
            s.SpawnBatch(
                items=[
                    s.Spawn(client_ref="d", objective="d", depends_on=["a"]),
                    s.Spawn(client_ref="a", objective="a"),
                    s.Spawn(client_ref="c", objective="c"),
                ]
            ),
        )
        async with asyncio.timeout(3):
            await gates["d"].wait()
        tasks = {i["client_ref"]: await app.store.run(i["run_id"]) for i in batch["items"]}
        assert tasks["a"].status == "SUCCEEDED" and tasks["c"].status not in {"SUCCEEDED", "FAILED"}
        assert "a done" in json.dumps(seen["d"].messages)
        assert sum(r.metadata["objective"] == "parent" for r in app.provider.requests) == 1


async def test_dependency_failures_propagate_transitively_in_forward_batch_order(settings):
    async def respond(request):
        if request.metadata["objective"] == "parent":
            await asyncio.Event().wait()
        raise RuntimeError("fixture failure")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        _, _, ctx = await paused_parent(app)
        batch = await app.rpc.session_spawn_batch(
            ctx,
            s.SpawnBatch(
                items=[
                    s.Spawn(client_ref="c", objective="c", depends_on=["b"]),
                    s.Spawn(client_ref="b", objective="b", depends_on=["a"]),
                    s.Spawn(client_ref="a", objective="a"),
                ]
            ),
        )
        out = await app.wait([i["run_id"] for i in batch["items"]], timeout=3)
        assert not out["pending_runs"] and len(out["failed_runs"]) == 3
        assert out["failed_runs"][0]["error"]["code"] == "dependency_failed"


async def test_wait_graph_includes_explicit_dependencies(settings):
    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        _, parent, ctx = await paused_parent(app)
        child = await app.rpc.session_spawn(ctx, s.Spawn(objective="child", depends_on=[parent.id]))
        with pytest.raises(Deadlock):
            await app.coordinator.wait([child["run_id"]], caller_run_id=parent.id)


@pytest.mark.parametrize("capacity", [1, 3])
async def test_mixed_wait_batch_releases_tools_and_workers(capacity, settings):
    settings.runtime.max_concurrent_runs = capacity
    settings.runtime.max_concurrent_tool_calls = 1

    async def respond(request):
        if request.metadata["objective"] == "child":
            return LLMResponse(content="done")
        records = results(request)
        if not records:
            return call("session_spawn_batch", items=[{"client_ref": "c", "objective": "child"}])
        if len(records) == 1:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_wait",
                        arguments={"run_ids": [records[0]["data"]["items"][0]["run_id"]]},
                    ),
                    ToolCall(name="file_exists", arguments={"path": "missing"}),
                ]
            )
        assert [r["ok"] for r in records] == [True, True, True]
        return LLMResponse(content="parent complete")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        parents = [await app.create_session("parent") for _ in range(3)]
        runs = [await app.send(p.id, "go") for p in parents]
        out = await app.wait([r.id for r in runs], timeout=4)
        assert not out["pending_runs"] and not out["failed_runs"]
        assert app.coordinator.max_active <= capacity


async def test_safe_resource_writes_overlap_but_conflicting_reads_wait(settings):
    gate, both = asyncio.Event(), asyncio.Event()
    active, maximum = 0, 0

    async def write(ctx, args):
        nonlocal active, maximum
        active += 1
        maximum = max(active, maximum)
        if active == 2:
            both.set()
        await gate.wait()
        active -= 1
        return {}

    async with AgentRuntime(settings) as app:
        session = await app.create_session("resources")
        run = await app.send(session.id, "go")
        await app.wait([run.id])
        ctx = context(app, session, run)
        app.registry.register(
            ToolDefinition(
                "test.write",
                "write",
                s.FilePath,
                write,
                frozenset(),
                SideEffect.IDEMPOTENT_WRITE,
                True,
                resource_access=lambda ctx, args: {args.path: "write"},
            )
        )
        tasks = [
            asyncio.create_task(app.registry.execute("test.write", {"path": p}, ctx))
            for p in ["a", "b"]
        ]
        async with asyncio.timeout(2):
            await both.wait()
        assert maximum == 2
        blocked = asyncio.create_task(app.registry.execute("test.write", {"path": "a"}, ctx))
        await asyncio.sleep(0)
        assert not blocked.done()
        gate.set()
        assert all(r["ok"] for r in await asyncio.gather(*tasks, blocked))
        assert not app.registry.claims


async def test_session_rpc_not_blocked_by_saturated_io(settings):
    settings.runtime.max_concurrent_tool_calls = 1
    started, release = asyncio.Event(), asyncio.Event()

    async def io(ctx, args):
        started.set()
        await release.wait()
        return {}

    async with AgentRuntime(settings) as app:
        session = await app.create_session("scope")
        run = await app.send(session.id, "go")
        await app.wait([run.id])
        ctx = context(app, session, run)
        app.registry.register(
            ToolDefinition("test.io", "io", s.Empty, io, frozenset(), concurrency_safe=True)
        )
        task = asyncio.create_task(app.registry.execute("test.io", {}, ctx))
        await started.wait()
        async with asyncio.timeout(1):
            response = await app.registry.execute("session_list", {}, ctx)
        assert response["ok"]
        release.set()
        await task


@pytest.mark.parametrize("quota", ["rpm", "tpm"])
async def test_shared_provider_rate_reservations_and_reconciliation(settings, quota):
    settings.llm.rate_window_seconds = 0.08
    if quota == "rpm":
        settings.llm.requests_per_minute = 1
    else:
        settings.llm.tokens_per_minute = 11000
    gate, entered = asyncio.Event(), asyncio.Event()
    arrivals = []

    async def respond(request):
        arrivals.append(time.monotonic())
        entered.set()
        if len(arrivals) == 1:
            await gate.wait()
        return LLMResponse(
            content="ok",
            usage=Usage(input_tokens=5, output_tokens=2, total_tokens=7, cached_tokens=3),
        )

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        first = await app.create_session("first")
        second = await app.create_session("second")
        a = await app.send(first.id, "go")
        await entered.wait()
        b = await app.send(second.id, "go")
        gate.set()
        out = await app.wait([a.id, b.id], timeout=3)
        assert not out["failed_runs"] and not out["pending_runs"]
        if quota == "rpm":
            assert arrivals[1] - arrivals[0] >= 0.07
        rows = await app.store.query("SELECT * FROM provider_requests")
        assert len(rows) == 2 and all(
            r["actual_tokens"] == 7 and r["cached_tokens"] == 3 for r in rows
        )
        assert (await app.store.run(a.id)).usage.cached_tokens == 3


async def test_batch_and_blocked_dependency_survive_restart(settings):
    gate = asyncio.Event()

    async def respond(request):
        await gate.wait()
        return LLMResponse(content="ok")

    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    async with app:
        _, _, ctx = await paused_parent(app)
        args = s.SpawnBatch(
            items=[
                s.Spawn(client_ref="a", objective="a"),
                s.Spawn(client_ref="b", objective="b", depends_on=["a"]),
            ],
            idempotency_key="durable",
        )
        batch = await app.rpc.session_spawn_batch(ctx, args)
    gate.set()
    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as recovered:
        replay = await recovered.rpc.session_spawn_batch(ctx, args)
        assert replay == batch
        out = await recovered.wait([i["run_id"] for i in batch["items"]], timeout=3)
        assert not out["failed_runs"] and not out["pending_runs"]
        assert len(await recovered.store.query("SELECT * FROM sessions")) == 3
        assert not await recovered.store.query("SELECT * FROM budget_reservations WHERE settled=0")


async def test_headless_waits_for_required_children_and_exports(settings, tmp_path):
    gate, child_started = asyncio.Event(), asyncio.Event()

    async def respond(request):
        if request.metadata["objective"] == "child":
            child_started.set()
            await gate.wait()
            return LLMResponse(content="child done")
        if not results(request):
            return call("session_spawn", objective="child")
        return LLMResponse(content="parent done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        run = await app.task_api.submit("task")
        await app.wait([run.id], timeout=3)
        await child_started.wait()
        incomplete = await app.task_api.wait(run.id, timeout=0.01)
        assert not incomplete["completed"] and incomplete["status"] == "INCOMPLETE"
        gate.set()
        assert (await app.task_api.wait(run.id, timeout=3))["succeeded"]
        result = await app.task_api.export(
            run.id, tmp_path / "result.json", tmp_path / "trace.jsonl"
        )
        assert len(result["runs"]) == 2 and result["analysis"]["parent_child_edges"]
        types = {
            json.loads(line)["type"]
            for line in (tmp_path / "trace.jsonl").read_text(encoding="utf-8").splitlines()
        }
        assert {"session.created", "request.arrived", "run.ready"} <= types


@pytest.mark.parametrize(
    "profile",
    ["single_sequential", "single_parallel_tools", "multi_sequential", "lsr_v1", "lsr_v2"],
)
async def test_profiles_change_tools_and_run_capacity(settings, profile):
    settings.profile = profile
    async with AgentRuntime(settings) as app:
        names = {
            t["function"]["name"] for t in app.registry.schemas(app.agent.default_tool_permissions)
        }
        assert ("session_spawn_batch" in names) == (profile == "lsr_v2")
        assert ("session_spawn" in names) == (not profile.startswith("single_"))
        assert app.coordinator.limit == (
            1
            if profile in {"single_sequential", "single_parallel_tools", "multi_sequential"}
            else settings.runtime.max_concurrent_runs
        )


async def test_explicit_workspace_grants_and_unknown_scope_denied(settings):
    async with AgentRuntime(settings) as app:
        a, b = await app.create_session("a"), await app.create_session("b")
        run = await app.send(b.id, "go")
        await app.wait([run.id])
        app.workspace.write(a.workspace_id, "shared.txt", "value")
        ctx = context(app, b, run)
        args = {"path": "shared.txt", "workspace_id": a.workspace_id}
        assert not (await app.registry.execute("file_read", args, ctx))["ok"]
        await app.task_api.grant_workspace(a.id, b.id)
        assert (await app.registry.execute("file_read", args, ctx))["data"]["content"] == "value"


def test_unknown_feature_flag_rejected():
    with pytest.raises(ValidationError):
        Settings(feature_flags={"decorative_unknown": True})


async def test_multiple_waits_in_one_batch_are_sequential_boundaries(settings):
    async def respond(request):
        if request.metadata["objective"] == "child":
            return LLMResponse(content="ok")
        data = results(request)
        if not data:
            return call("session_spawn", objective="child")
        if len(data) == 1:
            rid = data[0]["data"]["run_id"]
            return LLMResponse(
                tool_calls=[
                    ToolCall(name="session_wait", arguments={"run_ids": [rid]}) for _ in range(2)
                ]
            )
        return LLMResponse(content="done")

    settings.runtime.max_concurrent_runs = 1
    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        run = await app.task_api.submit("parent")
        assert (await app.task_api.wait(run.id, timeout=3))["succeeded"]
        assert app.coordinator.active == 0


async def test_legacy_spawn_fingerprints_migrate_from_durable_arguments(settings):
    async def respond(request):
        if not results(request):
            return call("session_spawn", objective="child", idempotency_key="legacy")
        return LLMResponse(content="done")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)

        def legacy(db):
            row = db.execute(
                "SELECT * FROM idempotency WHERE scope=? AND key='legacy'", ("spawn:" + session.id,)
            ).fetchone()
            result = json.loads(row["result"])["result"]
            db.execute(
                "UPDATE idempotency SET result=? WHERE scope=? AND key='legacy'",
                (json.dumps(result), "spawn:" + session.id),
            )
            return result

        original = await app.store.tx(legacy)
    async with AgentRuntime(settings) as app:
        replay = await app.rpc.session_spawn(
            context(app, session, run), s.Spawn(objective="child", idempotency_key="legacy")
        )
        assert replay == original
        with pytest.raises(Conflict):
            await app.rpc.session_spawn(
                context(app, session, run), s.Spawn(objective="changed", idempotency_key="legacy")
            )


async def test_tpm_reservation_releases_only_actual_unused_tokens(settings):
    settings.llm.tokens_per_minute = 11000
    settings.llm.rate_window_seconds = 5
    first_inflight, release = asyncio.Event(), asyncio.Event()
    seen = []

    async def respond(request):
        seen.append(request)
        if len(seen) == 1:
            first_inflight.set()
            await release.wait()
        return LLMResponse(
            content="ok", usage=Usage(input_tokens=5, output_tokens=2, total_tokens=7)
        )

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        sessions = [await app.create_session(str(i)) for i in range(2)]
        a = await app.send(sessions[0].id, "go")
        await first_inflight.wait()
        b = await app.send(sessions[1].id, "go")
        await status(app, b.id, {RunStatus.RUNNING})
        assert len(seen) == 1
        release.set()
        out = await app.wait([a.id, b.id], timeout=2)
        assert not out["pending_runs"] and not out["failed_runs"]
        assert len(seen) == 2


async def test_profile_cannot_disable_configured_hard_rate_limit(settings):
    settings.profile = "lsr_v1"
    settings.llm.requests_per_minute = 1
    settings.llm.rate_window_seconds = 0.06
    arrivals = []

    async def respond(request):
        arrivals.append(time.monotonic())
        return LLMResponse(content="ok")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        sessions = [await app.create_session(str(i)) for i in range(2)]
        runs = [await app.send(session.id, "go") for session in sessions]
        await app.wait([r.id for r in runs], timeout=2)
        assert len(arrivals) == 2 and arrivals[1] - arrivals[0] >= 0.05


async def test_priority_fairness_aging_and_single_writer(settings):
    settings.runtime.max_concurrent_runs = 1
    order = []

    async def respond(request):
        order.append(request.metadata["objective"])
        return LLMResponse(content="ok")

    from lsr.storage import get_run, save_run

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        app.coordinator.closing = True
        sessions = [
            await app.create_session(name) for name in ["background-old", "interactive", "normal"]
        ]
        runs = [await app.send(session.id, "go") for session in sessions]

        def priorities(db):
            for i, r in enumerate(runs):
                run = get_run(db, r.id)
                run.priority_hint = ["background", "interactive", "normal"][i]
                if i == 0:
                    run.created_at -= 6
                save_run(db, run)

        await app.store.tx(priorities)
        app.coordinator.closing = False
        await app.coordinator.dispatch()
        out = await app.wait([r.id for r in runs], timeout=3)
        assert not out["pending_runs"] and order[0] == "background-old"


async def test_dependency_explicitly_accepts_failed_result(settings):
    async def respond(request):
        objective = request.metadata["objective"]
        if objective == "parent":
            await asyncio.Event().wait()
        if objective == "a":
            raise RuntimeError("fixture")
        assert any('"status": "FAILED"' in (m.get("content") or "") for m in request.messages)
        return LLMResponse(content="handled failure")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        _, _, ctx = await paused_parent(app)
        batch = await app.rpc.session_spawn_batch(
            ctx,
            s.SpawnBatch(
                items=[
                    s.Spawn(client_ref="a", objective="a"),
                    s.Spawn(
                        client_ref="b",
                        objective="b",
                        depends_on=["a"],
                        accept_dependency_failures=True,
                    ),
                ]
            ),
        )
        b = batch["items"][1]["run_id"]
        await app.wait([b], timeout=3)
        assert (await app.store.run(b)).status == "SUCCEEDED"


async def test_control_input_runs_at_checkpoint_with_one_worker(settings):
    from lsr.models import IncomingMessage

    settings.runtime.max_concurrent_runs = 1
    first_started, finish_first = asyncio.Event(), asyncio.Event()

    async def respond(request):
        if request.metadata["objective"] == "Help the user and coordinate ongoing work":
            if not results(request):
                first_started.set()
                await finish_first.wait()
                return call("file_exists", path="missing")
            await asyncio.Event().wait()
        return LLMResponse(content="control responded")

    async with AgentRuntime(settings, provider=MockProvider(responder=respond)) as app:
        main = await app.receive(IncomingMessage(content="long work"))
        await first_started.wait()
        incoming = IncomingMessage(content="status query")
        control = await app.receive(incoming)
        finish_first.set()
        await app.wait([control.id], timeout=3)
        assert (await app.store.run(control.id)).status == "SUCCEEDED"
        assert (await app.store.run(main.id)).status not in {"SUCCEEDED", "FAILED"}
        assert (await app.store.run(control.id)).correlation_id == incoming.id
        assert app.coordinator.max_active == 1


async def test_restart_partial_mixed_wait_does_not_repeat_completed_write(settings):
    child_started, hold_child, write_done = asyncio.Event(), asyncio.Event(), asyncio.Event()
    writes = 0

    async def respond(request):
        if request.metadata["objective"] == "child":
            child_started.set()
            await hold_child.wait()
            return LLMResponse(content="child result")
        data = results(request)
        if not data:
            return call("session_spawn", objective="child")
        if len(data) == 1:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_wait", arguments={"run_ids": [data[0]["data"]["run_id"]]}
                    ),
                    ToolCall(name="test_write", arguments={}),
                ]
            )
        return LLMResponse(content="done")

    async def write(ctx, args):
        nonlocal writes
        writes += 1
        write_done.set()
        return {}

    def register(app):
        app.registry.register(
            ToolDefinition(
                "test.write",
                "write",
                s.Empty,
                write,
                frozenset(),
                SideEffect.NON_IDEMPOTENT_WRITE,
                True,
                resource_access={"output": "write"},
            )
        )

    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    register(app)
    async with app:
        run = await app.task_api.submit("parent")
        await write_done.wait()
        await child_started.wait()
        await status(app, run.id, {RunStatus.WAITING})
        async with asyncio.timeout(2):
            while not await app.store.query(
                "SELECT 1 FROM tool_calls WHERE name='test_write' AND status='COMPLETED'"
            ):
                app.events.changed.clear()
                await app.events.changed.wait()
    hold_child.set()
    app = AgentRuntime(settings, provider=MockProvider(responder=respond))
    register(app)
    async with app:
        out = await app.task_api.wait(run.id, timeout=3)
        assert out["succeeded"] and writes == 1
        assert not await app.store.query("SELECT * FROM wait_conditions")


def test_observed_path_joins_parallel_spans_without_double_counting():
    from lsr.tracing import analyze

    events = []

    def add(run, kind, stamp, **payload):
        events.append(
            {
                "sequence": len(events),
                "run_id": run,
                "type": kind,
                "timestamp": stamp,
                "payload": {"process_id": 1, "monotonic": stamp, **payload},
            }
        )

    add("parent", "run.queued", 0)
    add("parent", "run.started", 0)
    add("parent", "tool.call.started", 1)
    add("child", "run.queued", 1, parent_run_id="parent")
    add("child", "run.started", 2, parent_run_id="parent")
    add("parent", "run.waiting", 2)
    add("parent", "wait.registered", 2, run_ids=["child"])
    add("child", "run.succeeded", 5, parent_run_id="parent")
    add("parent", "run.resumed", 5)
    add("parent", "run.started", 5)
    add("parent", "run.succeeded", 6)
    analysis = analyze(events, 2, 2)
    assert analysis["observed_critical_path"] == ["parent", "child", "parent"]
    assert analysis["observed_critical_path_seconds"] == 6
    assert analysis["run_busy_union_seconds"] == 6


async def test_forward_batch_dependency_in_restricted_scope(settings):
    async with AgentRuntime(settings, provider=MockProvider(delay=1)) as app:
        parent, _, ctx = await paused_parent(app)
        from lsr.storage import get_session, save_session

        def restrict(db):
            session = get_session(db, parent.id)
            session.allowed_session_ids = []
            save_session(db, session)

        await app.store.tx(restrict)
        batch = await app.rpc.session_spawn_batch(
            ctx,
            s.SpawnBatch(
                items=[
                    s.Spawn(client_ref="b", objective="b", depends_on=["a"]),
                    s.Spawn(client_ref="a", objective="a"),
                ]
            ),
        )
        child_b = await app.store.session(batch["items"][0]["session_id"])
        assert batch["items"][1]["session_id"] in child_b.allowed_session_ids


@pytest.mark.parametrize("request_budget", [1, 2])
async def test_transport_retries_share_provider_quota_and_request_budget(
    settings, monkeypatch, request_budget
):
    import httpx

    from lsr.providers.openai_compatible import OpenAICompatibleProvider

    monkeypatch.setenv("LSR_API_KEY", "mock-transport-key")
    settings.llm.provider = "openai"
    settings.llm.requests_per_minute = 1
    settings.llm.rate_window_seconds = 0.06
    settings.llm.max_retries = 1
    settings.budget.max_llm_calls = request_budget
    arrivals = []

    async def handler(request):
        arrivals.append(time.monotonic())
        if len(arrivals) == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 2,
                    "total_tokens": 7,
                    "prompt_tokens_details": {"cached_tokens": 3},
                },
            },
        )

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="https://mock.invalid/v1/"
    )
    provider = OpenAICompatibleProvider(settings.llm, client=client)
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("retry")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        final = await app.store.run(run.id)
        assert len(arrivals) == request_budget
        assert final.usage.llm_calls == request_budget
        if request_budget == 2:
            assert final.status == "SUCCEEDED" and arrivals[1] - arrivals[0] >= 0.05
            assert final.usage.cached_tokens == 3
        else:
            assert final.status == "FAILED" and final.error["code"] == "budget_exhausted"
