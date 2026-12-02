import asyncio
import json

import httpx
import pytest

from lsr import AgentRuntime, RunStatus
from lsr.config import LLMConfig
from lsr.errors import Conflict, ProviderError
from lsr.models import LLMRequest, LLMResponse
from lsr.providers.mock import MockProvider
from lsr.providers.openai_compatible import OpenAICompatibleProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, transition
from lsr.tools.registry import SideEffect, ToolDefinition

from .helpers import call, results, status


async def test_queued_recovery_persistent_agent_and_same_session(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("persist")
        run = await app.send(session.id, "queued input")
        agent_id = app.agent.id
    async with AgentRuntime(settings) as restarted:
        assert restarted.agent.id == agent_id
        await restarted.wait([run.id], timeout=3)
        assert (await restarted.store.run(run.id)).status == RunStatus.SUCCEEDED
        again = await restarted.send(session.id, "follow up")
        await restarted.wait([again.id], timeout=3)
        assert again.id != run.id and again.session_id == run.session_id


async def test_interrupted_llm_run_recovery(settings):
    entered = asyncio.Event()

    async def slow(request):
        entered.set()
        await asyncio.Event().wait()

    async with AgentRuntime(settings, provider=MockProvider(responder=slow)) as app:
        session = await app.create_session("interrupt")
        run = await app.send(session.id, "go")
        await entered.wait()
    async with AgentRuntime(settings) as restarted:
        await restarted.wait([run.id], timeout=3)
        complete = await restarted.store.run(run.id)
        assert complete.status == RunStatus.SUCCEEDED
        assert complete.usage.llm_calls == 2
        types = [event["type"] for event in await restarted.events.read()]
        assert "run.interrupted" in types and "recovery.checked" in types


async def test_restart_parent_waiting_child_no_duplicate_spawn_or_result(settings):
    child_entered = asyncio.Event()

    async def responder(request):
        if request.metadata["objective"] == "child":
            child_entered.set()
            await asyncio.Event().wait()
        records = results(request)
        if not records:
            return call("session_spawn", title="child", objective="child")
        if len(records) == 1:
            return call("session_wait", run_ids=[records[0]["data"]["run_id"]])
        return LLMResponse(content="integrated")

    async with AgentRuntime(settings, provider=MockProvider(responder=responder)) as app:
        parent = await app.create_session("parent")
        run = await app.send(parent.id, "go")
        await status(app, run.id, {RunStatus.WAITING})
        await child_entered.wait()
        assert len(await app.store.query("SELECT * FROM wait_conditions")) == 1

    def resume_responder(request):
        return LLMResponse(
            content="child result" if request.metadata["objective"] == "child" else "integrated"
        )

    async with AgentRuntime(
        settings, provider=MockProvider(responder=resume_responder)
    ) as restarted:
        await restarted.wait([run.id], timeout=4)
        assert (await restarted.store.run(run.id)).status == RunStatus.SUCCEEDED
        assert len(await restarted.store.query("SELECT * FROM sessions")) == 2
        assert (
            len(await restarted.store.query("SELECT * FROM tool_calls WHERE name='session_spawn'"))
            == 1
        )
        assert (
            len(
                await restarted.store.query(
                    "SELECT * FROM messages WHERE run_id=? AND role='tool'", (run.id,)
                )
            )
            == 2
        )


@pytest.mark.parametrize(
    "effect", [SideEffect.READ_ONLY, SideEffect.IDEMPOTENT_WRITE, SideEffect.NON_IDEMPOTENT_WRITE]
)
async def test_pending_tool_recovery_and_unknown_side_effect_confirmation(settings, effect):
    entered = asyncio.Event()
    executions = 0

    async def hanging(ctx, args):
        nonlocal executions
        executions += 1
        entered.set()
        await asyncio.Event().wait()

    provider = MockProvider([call("custom_action")])
    async with AgentRuntime(settings, provider=provider) as app:
        app.registry.register(
            ToolDefinition("custom.action", "action", s.Empty, hanging, frozenset(), effect)
        )
        session = await app.create_session("recover tool")
        run = await app.send(session.id, "go")
        await entered.wait()

    async def successful(ctx, args):
        nonlocal executions
        executions += 1
        return {"done": True}

    restarted = AgentRuntime(settings, provider=MockProvider([LLMResponse(content="done")]))
    restarted.registry.register(
        ToolDefinition("custom.action", "action", s.Empty, successful, frozenset(), effect)
    )
    async with restarted:
        if effect == SideEffect.NON_IDEMPOTENT_WRITE:
            interrupted = await restarted.store.run(run.id)
            assert interrupted.status == RunStatus.SUSPENDED
            assert executions == 1
            with pytest.raises(Conflict):
                await restarted.coordinator.resume(run.id)
            pending = await restarted.store.query(
                "SELECT id FROM tool_calls WHERE status='UNKNOWN'"
            )
            await restarted.resolve_tool(
                pending[0]["id"], confirmed_result={"external_receipt": "ok"}
            )
            await restarted.coordinator.resume(run.id)
        await restarted.wait([run.id], timeout=3)
        assert (await restarted.store.run(run.id)).status == RunStatus.SUCCEEDED
        assert executions == (1 if effect == SideEffect.NON_IDEMPOTENT_WRITE else 2)


async def test_confirmed_tool_result_not_reexecuted_after_restart(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("persisted response")
        run = await app.send(session.id, "go")
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.RUNNING))
        response = call("file_write", path="out.txt", content="written")
        await app.persist_response(run.id, response, 1, 0)
        calls = await app.store.query("SELECT * FROM tool_calls WHERE run_id=?", (run.id,))
        await app.execute_call(run.id, calls[0])
        # Crash boundary: result committed but corresponding protocol message not appended.
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.INTERRUPTED))
    async with AgentRuntime(
        settings, provider=MockProvider([LLMResponse(content="done")])
    ) as restarted:
        await restarted.wait([run.id], timeout=3)
        assert (await restarted.store.run(run.id)).usage.tool_calls == 1
        assert len(await restarted.store.query("SELECT * FROM messages WHERE role='tool'")) == 1
        assert restarted.workspace.read(session.workspace_id, "out.txt") == "written"


async def test_database_single_process_lease(settings):
    async with AgentRuntime(settings):
        with pytest.raises(Conflict, match="already owns"):
            async with AgentRuntime(settings):
                pytest.fail("Two runtimes acquired one database")


async def test_provider_payload_mapping_usage_and_retry(settings, monkeypatch):
    monkeypatch.setenv("LSR_API_KEY", "test-not-real")
    requests = []

    def endpoint(request):
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call1",
                                    "type": "function",
                                    "function": {"name": "file_read", "arguments": '{"path":"x"}'},
                                }
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 20, "completion_tokens": 5, "total_tokens": 25},
            },
        )

    client = httpx.AsyncClient(
        base_url="https://mock.test/v1/", transport=httpx.MockTransport(endpoint)
    )
    provider = OpenAICompatibleProvider(LLMConfig(provider="openai"), client=client)
    response = await provider.generate(
        LLMRequest(
            model="test", messages=[{"role": "user", "content": "go"}], max_output_tokens=123
        )
    )
    assert len(requests) == 2 and requests[0]["max_completion_tokens"] == 123
    assert response.tool_calls[0].name == "file_read" and response.usage.total_tokens == 25
    assert provider.retry_count == 1
    await provider.close()


@pytest.mark.parametrize("http_status,expected", [(400, 1), (401, 1), (503, 3)])
async def test_provider_retry_bounds(monkeypatch, http_status, expected):
    monkeypatch.setenv("LSR_API_KEY", "test")
    count = 0

    def endpoint(request):
        nonlocal count
        count += 1
        return httpx.Response(http_status, headers={"retry-after": "0"})

    client = httpx.AsyncClient(
        base_url="https://mock.test/v1/", transport=httpx.MockTransport(endpoint)
    )
    provider = OpenAICompatibleProvider(LLMConfig(provider="openai"), client=client)
    with pytest.raises(ProviderError):
        await provider.generate(LLMRequest(model="x", messages=[]))
    assert count == expected
    await provider.close()


def test_real_provider_missing_key_is_explicit(monkeypatch):
    monkeypatch.delenv("LSR_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="LSR_API_KEY"):
        OpenAICompatibleProvider(LLMConfig(provider="openai"))
