"""Behavioral evidence for remaining specification clauses and benchmark failure paths."""

import asyncio
import json
import sys
from dataclasses import replace
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError as ModelValidationError

from lsr import AgentRuntime, Budget, RunStatus
from lsr.budget import enforce_ancestry
from lsr.config import LLMConfig
from lsr.errors import BudgetExceeded, PermissionDenied
from lsr.models import LLMRequest, LLMResponse, ToolCall
from lsr.providers.mock import MockProvider
from lsr.providers.openai_compatible import OpenAICompatibleProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, save_run, transition

from .helpers import call, context, results


async def test_memory_and_artifact_are_injected_only_after_explicit_tool_reads(settings):
    async with AgentRuntime(settings) as app:
        session = await app.create_session("on-demand data")
        old = await app.send(session.id, "go")
        await app.wait([old.id], timeout=3)
        ctx = context(app, session, old)
        memory = await app.rpc.memory_write(
            ctx, s.MemoryWrite(key="fact", content="MEMORY_SENTINEL")
        )
        artifact = await app.rpc.artifact_write(
            replace(ctx, call_id="artifact"),
            s.ArtifactWrite(name="data", content="ARTIFACT_SENTINEL"),
        )
        app.coordinator.closing = True
        current = await app.send(session.id, "read relevant data")
        before = await app.context.build(current, 100)
        assert "MEMORY_SENTINEL" not in json.dumps(before.messages)
        assert "ARTIFACT_SENTINEL" not in json.dumps(before.messages)
        await app.store.tx(lambda db: transition(db, get_run(db, current.id), RunStatus.RUNNING))
        await app.persist_response(
            current.id,
            LLMResponse(
                tool_calls=[
                    ToolCall(name="memory_read", arguments={"memory_id": memory["memory_id"]}),
                    ToolCall(
                        name="artifact_read", arguments={"artifact_id": artifact["artifact_id"]}
                    ),
                ]
            ),
            1,
            0,
        )
        calls = await app.store.query(
            "SELECT * FROM tool_calls WHERE run_id=? ORDER BY rowid", (current.id,)
        )
        await app.execute_batch(current.id, calls)
        after = await app.context.build(await app.store.run(current.id), 100)
        assert "MEMORY_SENTINEL" in json.dumps(after.messages)
        assert "ARTIFACT_SENTINEL" in json.dumps(after.messages)


async def test_model_discovers_and_corrects_existing_session_without_disturbing_other_work(
    settings,
):
    gate, independent_entered = asyncio.Event(), asyncio.Event()

    async def responder(request):
        objective = request.metadata["objective"]
        output = results(request)
        if objective == "independent":
            independent_entered.set()
            await gate.wait()
            return LLMResponse(content="independent result")
        if objective == "existing goal":
            text = next(m["content"] for m in reversed(request.messages) if m["role"] == "user")
            return LLMResponse(content="corrected" if text == "apply correction" else "initial")
        if not output:
            return call("session_list", query="existing goal")
        if len(output) == 1:
            return call(
                "session_send",
                session_id=output[0]["data"]["sessions"][0]["session_id"],
                message="apply correction",
            )
        if len(output) == 2:
            return call("session_wait", run_ids=[output[1]["data"]["run_id"]])
        return LLMResponse(content=output[2]["data"]["completed_runs"][0]["result_summary"])

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        target = await app.create_session("existing goal")
        first = await app.send(target.id, "initial request")
        await app.wait([first.id], timeout=3)
        independent = await app.create_session("independent")
        other = await app.send(independent.id, "work")
        await independent_entered.wait()
        controller = await app.create_session("correction controller")
        correction = await app.send(controller.id, "modify the previous task")
        await app.wait([correction.id], timeout=3)
        assert (await app.store.run(correction.id)).result == "corrected"
        assert (await app.store.run(other.id)).status == RunStatus.RUNNING
        assert (
            len(await app.store.query("SELECT id FROM runs WHERE session_id=?", (target.id,))) == 2
        )
        gate.set()
        await app.wait([other.id], timeout=3)


async def test_known_subtree_overrun_stops_new_sibling_work(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("budget tree")
        parent = await app.send(session.id, "go")
        ctx = context(app, session, parent)
        budget = Budget(
            max_steps=10,
            max_llm_calls=10,
            max_input_tokens=1000,
            max_output_tokens=1000,
            max_total_tokens=2000,
            max_tool_calls=10,
            max_child_sessions=0,
        )
        a = await app.rpc.session_spawn(ctx, s.Spawn(title="a", objective="a", budget=budget))
        b = await app.rpc.session_spawn(
            replace(ctx, call_id="b"), s.Spawn(title="b", objective="b", budget=budget)
        )

        def overrun(db):
            child = get_run(db, a["run_id"])
            child.usage.input_tokens = child.usage.total_tokens = 300000
            save_run(db, child)

        await app.store.tx(overrun)
        with pytest.raises(BudgetExceeded):
            await app.store.tx(lambda db: enforce_ancestry(db, get_run(db, b["run_id"])))


@pytest.mark.parametrize("value", [True, "100", -1, float("inf")])
def test_budget_token_counter_rejects_invalid_types_and_values(value):
    with pytest.raises(ModelValidationError):
        Budget(max_tokens=value)


async def test_benchmark_recovery_failure_is_scored_without_waiting_for_full_timeout(
    tmp_path, monkeypatch
):
    import benchmarks.runner as runner
    from benchmarks.scenarios import Scenario

    monkeypatch.setattr(Scenario, "respond", lambda self, request: LLMResponse(content="4"))
    async with asyncio.timeout(3):
        result = await runner.sample(tmp_path, "failure-recovery", "sequential", 0.01)
    assert not result["success"] and not result["recovery_success"]
    assert result["error"]["code"] == "recovery_not_exercised"


async def test_provider_accepts_valid_null_tool_call_array(monkeypatch):
    monkeypatch.setenv("LSR_API_KEY", "test-not-real")
    client = httpx.AsyncClient(
        base_url="https://test.invalid/",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {"content": "answer", "tool_calls": None},
                            "finish_reason": "stop",
                        }
                    ]
                },
            )
        ),
    )
    provider = OpenAICompatibleProvider(LLMConfig(), client=client)
    try:
        response = await provider.generate(LLMRequest(model="test", messages=[]))
        assert response.content == "answer" and not response.tool_calls
    finally:
        await provider.close()


async def test_windows_console_cancellation_does_not_start_executor_reader(monkeypatch):
    from lsr.channels.cli import CLIChannel

    monkeypatch.setitem(sys.modules, "msvcrt", SimpleNamespace(kbhit=lambda: False))
    reader = asyncio.create_task(CLIChannel().read_windows_console())
    await asyncio.sleep(0.01)
    reader.cancel()
    await asyncio.gather(reader, return_exceptions=True)
    assert reader.cancelled()


async def test_explicit_session_scope_cannot_be_bypassed_through_send(settings):
    async with AgentRuntime(settings) as app:
        target = await app.create_session("unrestricted target")
        source = await app.create_session("restricted source", allowed_session_ids=[target.id])
        run = await app.send(source.id, "go")
        await app.wait([run.id], timeout=3)
        with pytest.raises(PermissionDenied):
            await app.rpc.session_send(
                context(app, source, run), s.Send(session_id=target.id, message="work")
            )


async def test_optional_skill_metadata_does_not_displace_required_context(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("ESSENTIAL_OBJECTIVE", instructions="ESSENTIAL_RULE")
        run = await app.send(session.id, "ESSENTIAL_INPUT")
        app.skills.registry["large-catalog-entry"] = {
            "name": "large-catalog-entry",
            "description": "catalog" * 30000,
            "content_hash": "test",
            "instructions": "guidance",
        }
        request = await app.context.build(run, 100)
        combined = json.dumps(request.messages)
        assert all(
            value in combined
            for value in ["ESSENTIAL_OBJECTIVE", "ESSENTIAL_RULE", "ESSENTIAL_INPUT"]
        )
        assert "catalogcatalog" not in combined


async def test_windows_console_decodes_surrogate_pair(monkeypatch, capsys):
    from lsr.channels.cli import CLIChannel

    keys = ["\ud83d", "\ude00", "\r"]
    monkeypatch.setitem(
        sys.modules, "msvcrt", SimpleNamespace(kbhit=lambda: bool(keys), getwch=lambda: keys.pop(0))
    )
    assert await CLIChannel().read_windows_console() == "😀\n"
    assert "😀" in capsys.readouterr().out


async def test_control_tools_respect_global_tool_limit(settings):
    settings.runtime.max_concurrent_tool_calls = 1
    active = maximum = 0
    async with AgentRuntime(settings) as app:
        session = await app.create_session("tool capacity")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)

        async def delayed_suspend(run_id, idempotency=None):
            nonlocal active, maximum
            active += 1
            maximum = max(maximum, active)
            await asyncio.sleep(0.01)
            active -= 1
            return {"run_id": run_id, "status": "RUNNING", "suspend_requested": True}

        app.coordinator.suspend = delayed_suspend
        ctx = context(app, session, run)
        replies = await asyncio.gather(
            *(
                app.registry.execute(
                    "session_suspend", {"run_id": run.id}, replace(ctx, call_id=str(index))
                )
                for index in range(4)
            )
        )
        assert all(reply["ok"] for reply in replies) and maximum == 1


async def test_cascade_cancel_validates_all_descendant_permissions_before_mutation(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        parent = await app.create_session("parent")
        child = await app.create_session("child", parent_session_id=parent.id)
        observer = await app.create_session("observer", allowed_session_ids=[parent.id])
        a, b, c = (
            await app.send(parent.id, "go"),
            await app.send(child.id, "go"),
            await app.send(observer.id, "go"),
        )
        with pytest.raises(PermissionDenied):
            await app.rpc.session_cancel(
                context(app, observer, c), s.Cancel(run_id=a.id, cascade=True)
            )
        assert (
            (await app.store.run(a.id)).status
            == (await app.store.run(b.id)).status
            == RunStatus.QUEUED
        )


async def test_mock_demo_reports_delegation_failure_instead_of_fabricating_success(settings):
    settings.runtime.max_child_sessions_per_session = 1
    async with AgentRuntime(settings) as app:
        parent = await app.create_session("DEMO_PARALLEL")
        run = await app.send(parent.id, "DEMO_PARALLEL")
        await app.wait([run.id], timeout=3)
        result = await app.store.run(run.id)
        assert "失败" in result.result and "综合报告" not in result.result
