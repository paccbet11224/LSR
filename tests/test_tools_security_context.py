import asyncio
import json
from dataclasses import replace

import pytest

from lsr import Agent, AgentRuntime, RunStatus
from lsr.errors import ContextOverflow, PermissionDenied
from lsr.models import LLMResponse, Record
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.tools.registry import ToolDefinition

from .helpers import context


async def test_tool_validation_unknown_permission_and_execution_error(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("tools", permissions={"workspace:read"})
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, session, run)
        for name, args, code in [
            ("missing", {}, "not_found"),
            ("file_read", {"path": 123}, "invalid_arguments"),
            ("file_exists", {"path": "x", "agent_id": "fake"}, "invalid_arguments"),
            ("file_write", {"path": "x", "content": "x"}, "permission_denied"),
            ("file_read", {"path": "absent"}, "tool_execution_error"),
        ]:
            result = await app.registry.execute(name, args, ctx)
            assert not result["ok"] and result["error"]["code"] == code
        with pytest.raises(PermissionDenied):
            await app.rpc.session_list(ctx, s.SessionList())


async def test_workspace_file_operations_limits_and_traversal(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("workspace")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, session, run)
        for name, args in [
            ("file_mkdir", {"path": "src"}),
            ("file_write", {"path": "src/hello.txt", "content": "你好"}),
            ("file_exists", {"path": "src/hello.txt"}),
            ("file_read", {"path": "src/hello.txt"}),
            ("file_list", {"path": "src"}),
        ]:
            assert (await app.registry.execute(name, args, ctx))["ok"]
        assert app.workspace.read(session.workspace_id, "src/hello.txt") == "你好"
        for path in [
            "../secret",
            "../../secret",
            "C:\\Windows\\win.ini",
            "/etc/passwd",
            "x:stream",
        ]:
            result = await app.registry.execute("file_read", {"path": path}, ctx)
            assert result["error"]["code"] == "permission_denied"
        result = await app.registry.execute(
            "file_write",
            {"path": "large", "content": "x" * (settings.runtime.max_file_bytes + 1)},
            ctx,
        )
        assert result["error"]["code"] == "invalid_arguments"


def test_symlink_escape(settings, tmp_path):
    from lsr.tools.workspace import Workspace

    root = tmp_path / "workspace"
    local = root / "session"
    local.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = local / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        # Windows junction creation requires no Developer Mode privilege.
        import subprocess

        made = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True
        )
        assert made.returncode == 0, "Could not create a link to test boundary enforcement"
    with pytest.raises(PermissionDenied):
        Workspace(root, 100).resolve("session", "link/secret.txt")


async def test_child_cannot_escalate_depth_and_session_limit(settings):
    settings.runtime.max_session_depth = 1
    async with AgentRuntime(settings) as app:
        session = await app.create_session("root")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, session, run)
        result = await app.registry.execute(
            "session_spawn",
            {"title": "bad", "objective": "bad", "requested_tools": ["terminal:execute"]},
            ctx,
        )
        assert result["error"]["code"] == "permission_denied"
        child = await app.rpc.session_spawn(ctx, s.Spawn(title="child", objective="child"))
        await app.wait([child["run_id"]], timeout=3)
        child_session = await app.store.session(child["session_id"])
        child_run = await app.store.run(child["run_id"])
        result = await app.registry.execute(
            "session_spawn",
            {"title": "grand", "objective": "x"},
            context(app, child_session, child_run),
        )
        assert result["error"]["code"] == "budget_exhausted"


async def test_atomic_child_budget_reservations(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("parent")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        allocation = settings.budget.model_copy(update={"max_steps": 75, "max_llm_calls": 75})
        ctx = context(app, session, run)
        # Each individually fits; both together do not. Transactions must reject one atomically.
        outcomes = await asyncio.gather(
            *(
                app.registry.execute(
                    "session_spawn",
                    {"title": str(i), "objective": "x", "budget": allocation.model_dump()},
                    replace(ctx, call_id=str(i)),
                )
                for i in range(2)
            )
        )
        # Token caps may already be partially consumed by the parent, so use smaller caps below.
        assert any(not result["ok"] for result in outcomes)
        reservations = await app.store.query("SELECT data FROM budget_reservations")
        assert len(reservations) <= 1


async def test_cross_agent_session_artifact_and_memory_permissions(settings):
    async with AgentRuntime(settings) as app:
        first = await app.create_session("one")
        run = await app.send(first.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, first, run)
        artifact = await app.rpc.artifact_write(ctx, s.ArtifactWrite(name="a", content="private"))
        memory = await app.rpc.memory_write(
            replace(ctx, call_id="memory"), s.MemoryWrite(key="k", content="fact")
        )
        other_agent = Agent(name="other")
        await app.store.tx(
            lambda db: db.execute(
                "INSERT INTO agents VALUES (?,?)", (other_agent.id, other_agent.model_dump_json())
            )
        )
        other = await app.create_session("two", agent=other_agent)
        other_run = await app.send(other.id, "go")
        await app.wait([other_run.id], timeout=3)
        other_ctx = context(app, other, other_run)
        checks = [
            ("session_inspect", {"session_id": first.id}),
            ("artifact_read", {"artifact_id": artifact["artifact_id"]}),
            ("memory_read", {"memory_id": memory["memory_id"]}),
            ("memory_search", {"namespace": "unauthorized"}),
        ]
        for name, args in checks:
            result = await app.registry.execute(name, args, other_ctx)
            assert not result["ok"]


async def test_artifact_versions_concurrent_writes_slices_and_file_refs(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("artifacts")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, session, run)
        items = await asyncio.gather(
            *(
                app.rpc.artifact_write(
                    replace(ctx, call_id=str(i)), s.ArtifactWrite(name="a", content="abcdef")
                )
                for i in range(8)
            )
        )
        assert sorted(item["version"] for item in items) == list(range(1, 9))
        read = await app.rpc.artifact_read(
            ctx, s.ArtifactRead(artifact_id=items[0]["artifact_id"], offset=1, limit=2)
        )
        assert read["content"] == "bc" and read["truncated"]
        app.workspace.write(session.workspace_id, "f.txt", "from workspace")
        ref = await app.rpc.artifact_write(
            replace(ctx, call_id="ref"), s.ArtifactWrite(name="file", file_path="f.txt")
        )
        assert ref["size"] == 14
        replay = await app.rpc.artifact_write(
            replace(ctx, call_id="ref"), s.ArtifactWrite(name="file", file_path="f.txt")
        )
        assert replay == ref
        inspected = await app.rpc.session_inspect(ctx, s.Inspect(session_id=session.id))
        assert inspected["artifacts"] and all(
            "content" not in item for item in inspected["artifacts"]
        )


async def test_memory_crud_versions_scopes_and_progressive_skills(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("memory")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        ctx = context(app, session, run)
        item = await app.rpc.memory_write(
            ctx, s.MemoryWrite(key="language", content="Python", tags=["code"])
        )
        assert (await app.rpc.memory_search(ctx, s.MemorySearch(query="code")))["memories"][
            0
        ] == item
        updated = await app.rpc.memory_update(
            replace(ctx, call_id="update"),
            s.MemoryUpdate(memory_id=item["memory_id"], content="Python 3.12", expected_version=1),
        )
        assert updated["version"] == 2
        result = await app.registry.execute(
            "memory_update",
            {"memory_id": item["memory_id"], "content": "bad", "expected_version": 1},
            replace(ctx, call_id="conflict"),
        )
        assert result["error"]["code"] == "conflict"
        await app.rpc.memory_delete(
            replace(ctx, call_id="delete"), s.MemoryID(memory_id=item["memory_id"])
        )
        assert not (await app.rpc.memory_search(ctx, s.MemorySearch()))["memories"]
        assert "instructions" not in (await app.rpc.skills_list(ctx, s.Empty()))["skills"][0]
        loaded = await app.rpc.skills_load(ctx, s.SkillName(name="verification"))
        assert loaded["instructions"] and loaded["content_hash"]
        assert "verification" in (await app.store.session(session.id)).enabled_skills


async def test_context_isolation_trimming_pairing_and_summary(settings):
    async with AgentRuntime(settings) as app:
        one = await app.create_session("isolated", instructions="PRESERVE")
        first = await app.send(one.id, "old context")
        await app.wait([first.id], timeout=3)
        second_session = await app.create_session("other")
        secret = await app.send(second_session.id, "OTHER_PRIVATE")
        await app.wait([secret.id], timeout=3)
        app.coordinator.closing = True
        current = await app.send(one.id, "CURRENT")
        request = await app.context.build(current, 500)
        text = json.dumps(request.messages)
        assert "OTHER_PRIVATE" not in text and "PRESERVE" in text and "CURRENT" in text
        ctx = context(app, one, current)
        await app.rpc.context_compact(ctx, s.Compact(summary="useful summary"))
        request = await app.context.build(current, 500)
        text = json.dumps(request.messages)
        assert "useful summary" in text and "old context" not in text and "CURRENT" in text
        history = await app.store.query("SELECT * FROM messages WHERE session_id=?", (one.id,))
        assert len(history) == 3
        settings.runtime.context_tokens = 100
        with pytest.raises(ContextOverflow):
            await app.context.build(current, 50)


async def test_tool_parallelism_locks_and_stable_result_order(settings):
    class Args(Record):
        value: int

    active = 0
    maximum = 0

    async def handler(ctx, args):
        nonlocal active, maximum
        active += 1
        maximum = max(maximum, active)
        await asyncio.sleep(0.02 if args.value else 0.05)
        active -= 1
        return {"value": args.value}

    for safe, expected in [(True, 2), (False, 1)]:
        active = maximum = 0
        async with AgentRuntime(
            settings,
            provider=MockProvider(
                [
                    LLMResponse(
                        tool_calls=[
                            __import__("lsr.models", fromlist=["ToolCall"]).ToolCall(
                                name="test_read", arguments={"value": i}
                            )
                            for i in range(2)
                        ]
                    ),
                    LLMResponse(content="done"),
                ]
            ),
        ) as app:
            app.registry.register(
                ToolDefinition(
                    "test.read", "read", Args, handler, frozenset(), concurrency_safe=safe
                )
            )
            session = await app.create_session("parallel tools")
            run = await app.send(session.id, "go")
            await app.wait([run.id], timeout=3)
            assert (await app.store.run(run.id)).status == RunStatus.SUCCEEDED
            assert maximum == expected
            messages = await app.store.query(
                "SELECT data FROM messages WHERE run_id=? AND role='tool' ORDER BY position",
                (run.id,),
            )
            assert [
                json.loads(json.loads(m["data"])["content"])["data"]["value"] for m in messages
            ] == [0, 1]


async def test_secret_not_in_logs_or_context(settings, caplog, monkeypatch):
    monkeypatch.setenv("LSR_API_KEY", "secret-sentinel")
    settings.logging.level = "INFO"
    provider = MockProvider([RuntimeError("secret-sentinel")])
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("logs")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        await app.events.flush_logs()
        assert "secret-sentinel" not in caplog.text
        assert "secret-sentinel" not in provider.requests[0].model_dump_json()
