"""Regression cases found by checking the original specification a second time."""

import asyncio
import json
import threading
from dataclasses import replace

import pytest
from pydantic import ValidationError as ModelValidationError

from lsr import AgentRuntime, Budget, RunStatus
from lsr.errors import PermissionDenied, ValidationError
from lsr.models import IncomingMessage, LLMResponse
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.storage import get_run, message, transition

from .helpers import context


async def test_final_response_and_completion_are_one_transaction(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        run = await app.receive(IncomingMessage(content="final atomicity"))
        await app.store.tx(lambda db: transition(db, get_run(db, run.id), RunStatus.RUNNING))
        await app.persist_response(run.id, LLMResponse(content="confirmed answer"), 10, 0.01)
        final = await app.store.run(run.id)
        assert final.status == RunStatus.SUCCEEDED and final.result == "confirmed answer"
        assert len(await app.pending_outputs()) == 1
    async with AgentRuntime(
        settings, provider=MockProvider([RuntimeError("must not request again")])
    ) as app:
        assert (await app.store.run(run.id)).result == "confirmed answer"
        assert not app.provider.requests


async def test_failed_history_does_not_inject_unpaired_tool_calls(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("history protocol")
        failed = await app.send(session.id, "old input")
        await app.store.tx(lambda db: transition(db, get_run(db, failed.id), RunStatus.RUNNING))
        await app.store.tx(
            lambda db: message(
                db,
                session.id,
                failed.id,
                "assistant",
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "unanswered",
                            "type": "function",
                            "function": {"name": "file_read", "arguments": "{}"},
                        }
                    ],
                },
            )
        )
        await app.finish(failed.id, RunStatus.CANCELLED)
        current = await app.send(session.id, "new input")
        request = await app.context.build(current, 100)
        assert "unanswered" not in json.dumps(request.messages)
        assert any(msg.get("content") == "new input" for msg in request.messages)
        assert (
            len(await app.store.query("SELECT * FROM messages WHERE run_id=?", (failed.id,))) == 2
        )


async def test_compaction_keeps_early_queued_current_input(settings):
    async with AgentRuntime(settings) as app:
        app.coordinator.closing = True
        session = await app.create_session("queued summary")
        first = await app.send(session.id, "old")
        second = await app.send(session.id, "preserve queued input")
        await app.store.tx(lambda db: transition(db, get_run(db, first.id), RunStatus.RUNNING))
        await app.finish(
            first.id,
            RunStatus.SUCCEEDED,
            result="old answer",
            final_message={"role": "assistant", "content": "old answer"},
        )
        await app.rpc.context_compact(
            context(app, session, second), s.Compact(summary="old summary")
        )
        request = await app.context.build(second, 100)
        assert any(msg.get("content") == "preserve queued input" for msg in request.messages)


@pytest.mark.parametrize("invalid", [float("inf"), float("nan")])
def test_nonfinite_budgets_are_invalid(invalid):
    with pytest.raises(ModelValidationError):
        Budget(timeout_seconds=invalid)


def test_documented_max_tokens_configuration_alias():
    assert Budget.model_validate({"max_tokens": 1234}).max_total_tokens == 1234


async def test_rpc_send_cannot_bypass_delegation_policy(settings):
    settings.agent.policy = {"delegable_permissions": ["session:send"]}
    async with AgentRuntime(settings) as app:
        sender = await app.create_session("sender")
        target = await app.create_session("target")
        run = await app.send(sender.id, "go")
        await app.wait([run.id], timeout=3)
        with pytest.raises(PermissionDenied):
            await app.rpc.session_send(
                context(app, sender, run), s.Send(session_id=target.id, message="work")
            )


async def test_rpc_validates_identity_consistency_and_arguments(settings):
    async with AgentRuntime(settings) as app:
        one, two = await app.create_session("one"), await app.create_session("two")
        a, b = await app.send(one.id, "go"), await app.send(two.id, "go")
        await app.wait([a.id, b.id], timeout=3)
        ctx = context(app, one, a)
        with pytest.raises(PermissionDenied):
            await app.rpc.session_list(replace(ctx, run_id=b.id), s.SessionList())
        with pytest.raises(ValidationError):
            await app.rpc.session_list(ctx, {"limit": -1})


async def test_file_thread_finishes_before_cancellation_releases_session(settings):
    entered = threading.Event()
    finish = threading.Event()
    async with AgentRuntime(settings) as app:
        session = await app.create_session("thread cancellation")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=3)
        original = app.workspace.write

        def slow_write(*args):
            entered.set()
            finish.wait(2)
            return original(*args)

        app.workspace.write = slow_write
        task = asyncio.create_task(
            app.rpc.file_operation(
                "write", context(app, session, run), s.FileWrite(path="out", content="data")
            )
        )
        await asyncio.to_thread(entered.wait, 1)
        task.cancel()
        await asyncio.sleep(0.02)
        still_waiting = not task.done()
        finish.set()
        await asyncio.gather(task, return_exceptions=True)
        assert still_waiting, (
            "Cancelled file handlers must retain their lock until the thread exits"
        )
