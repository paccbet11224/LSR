import asyncio
import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from benchmarks.realmem.__main__ import DurableMeter, execute
from benchmarks.realmem.demo import fixture, respond
from benchmarks.realmem.export import generation_results
from benchmarks.realmem.method import MethodFailure, ProjectReuse, method_settings
from benchmarks.realmem.protocol import Episode, Event
from lsr import AgentRuntime
from lsr.config import StorageConfig
from lsr.errors import BudgetExceeded
from lsr.models import LLMResponse
from lsr.providers.mock import MockProvider


def payload(request):
    return json.loads(next(m["content"] for m in reversed(request.messages) if m["role"] == "user"))


def test_official_shape_is_allowlisted_and_queries_precede_observation():
    data = fixture()
    data["_metadata"]["persona"] = "SECRET_PERSONA"
    for s in data["dialogues"]:
        s["current_time"] = "SECRET_TIME"
        s["session_uuid"] = "SECRET_PROJECT_LABEL"
        for t in s["dialogue_turns"]:
            t.update(
                topic="SECRET_TOPIC", memory_used=["SECRET_MEMORY"], category_name="SECRET_GRADE"
            )
    episode = Episode.from_dict(data)
    visible = "".join(e.payload_json for e in episode.events)
    assert (
        "SECRET" not in visible
        and "ANNOTATION" not in visible
        and "hidden-project-label" not in visible
    )
    third = [e for e in episode.events if e.session_index == 3]
    assert [e.kind for e in third] == ["query", "query", "observe"]
    assert all(set(e.payload) == {"question"} for e in third[:2])
    assert "1500" not in "".join(e.payload_json for e in third[:2])


@pytest.mark.parametrize(
    "defect", ["duplicate_query", "bad_speaker", "bad_query_type", "empty_turns"]
)
def test_input_errors_fail_closed(defect):
    data = fixture()
    if defect == "duplicate_query":
        data["dialogues"][2]["dialogue_turns"][2]["query_id"] = "Q-0001"
    elif defect == "bad_speaker":
        data["dialogues"][0]["dialogue_turns"][0]["speaker"] = "System"
    elif defect == "bad_query_type":
        data["dialogues"][0]["dialogue_turns"][0]["is_query"] = "false"
    else:
        data["dialogues"][0]["dialogue_turns"] = []
    with pytest.raises(ValueError):
        Episode.from_dict(data)


@pytest.mark.parametrize(
    "mode,workers,reuses",
    [("project_reuse", 2, 3), ("shared_worker", 1, 4), ("fresh_worker", 5, 0)],
)
async def test_actual_sessions_temporal_snapshots_and_query_isolation(
    settings, mode, workers, reuses
):
    provider = MockProvider(responder=respond)
    episode = Episode.from_dict(fixture())
    async with AgentRuntime(method_settings(settings), provider=provider) as app:
        method = ProjectReuse(app, episode, mode=mode)
        report = await method.run()
        assert report["complete"] and report["reuse_count"] == reuses
        observations = [r for r in report["results"] if r["kind"] == "observe"]
        assert len({r["worker_session_id"] for r in observations}) == workers
        assert len({r["worker_run_id"] for r in observations}) == 5
        questions = [r for r in report["results"] if r["kind"] == "query"]
        assert [r["generated_answer"] for r in questions] == [
            "Trip: 1000 CNY",
            "Trip: 1000 CNY",
            "Renovation: 7000 CNY",
            "Trip: 1500 CNY; Renovation: 7000 CNY",
        ]
        assert questions[0]["supplied_memory"] == questions[1]["supplied_memory"]
        assert report["state"]["projects"]["p0001"]["facts"]["budget"]["version"] == 2
        assert report["usage"]["llm_calls"] == len(provider.requests) == 18
        assert not any(request.tools for request in provider.requests)
        assert "ANNOTATION_MUST_NOT_REACH_MODEL" not in json.dumps(
            [r.messages for r in provider.requests]
        )
        answer_requests = [
            r for r in provider.requests if r.metadata["objective"] == "RealMem answer"
        ]
        assert len({r.metadata["session_id"] for r in answer_requests}) == 4
        for r in answer_requests:
            assert not any(m["role"] == "assistant" for m in r.messages)
        updates = [r for r in provider.requests if r.metadata["objective"] == "RealMem update"]
        if mode == "project_reuse":
            assert "Renovation budget is 7000" not in json.dumps(updates[2].messages)
            assert "Trip budget is 1000" in json.dumps(updates[2].messages)
        if mode == "shared_worker":
            assert "Trip budget is 1000" in json.dumps(updates[1].messages)
        if mode == "fresh_worker":
            assert not any(m["role"] == "assistant" for r in updates for m in r.messages)
        exported = generation_results(report, episode)
        assert exported[questions[0]["question"]]["id"] == "Q-0001"
        assert report["official_quality_scores"] is None and report["native_delegation_calls"] == 0
        # Replaying completed work must not call the model or append revisions.
        await method.run()
        assert len(provider.requests) == 18


async def test_cannot_skip_a_session_or_submit_a_forged_event(settings):
    episode = Episode.from_dict(fixture())
    provider = MockProvider(responder=respond)
    async with AgentRuntime(method_settings(settings), provider=provider) as app:
        method = ProjectReuse(app, episode)
        with pytest.raises(ValueError, match="chronological"):
            await method.process(episode.events[1])
        with pytest.raises(ValueError, match="bound episode"):
            await method.process(Event(0, "observe", 1, None, '{"turns":[]}'))
        assert not provider.requests


async def test_restart_keeps_worker_id_state_and_completed_calls(settings):
    episode = Episode.from_dict(fixture())
    config = method_settings(settings)
    first = MockProvider(responder=respond)
    async with AgentRuntime(config, provider=first) as app:
        method = ProjectReuse(app, episode)
        initial = await method.process(episode.events[0])
    second = MockProvider(responder=respond)
    async with AgentRuntime(config, provider=second) as app:
        report = await ProjectReuse(app, episode).run()
        obs = [r for r in report["results"] if r["kind"] == "observe"]
        assert obs[2]["worker_session_id"] == initial["worker_session_id"]
        assert len(first.requests) == 2 and len(second.requests) == 16
        with pytest.raises(ValueError, match="different"):
            await ProjectReuse(app, episode, mode="shared_worker").initialize()


async def test_crash_after_inference_before_commit_does_not_duplicate_model_work(settings):
    episode = Episode.from_dict(fixture())
    config = method_settings(settings)
    provider = MockProvider(responder=respond)
    async with AgentRuntime(config, provider=provider) as app:
        method = ProjectReuse(app, episode)
        original = app.store.tx

        async def gap(fn):
            if fn.__name__ == "commit":
                raise asyncio.CancelledError()
            return await original(fn)

        app.store.tx = gap
        with pytest.raises(asyncio.CancelledError):
            await method.process(episode.events[0])
        assert (await method.state())["cursor"] == 0
        assert len(provider.requests) == 2
    after = MockProvider(responder=respond)
    async with AgentRuntime(config, provider=after) as app:
        method = ProjectReuse(app, episode)
        result = await method.process(episode.events[0])
        assert result["reused_worker"] is False
        assert not after.requests
        assert (await method.state())["projects"]["p0001"]["facts"]["budget"]["version"] == 1


@pytest.mark.parametrize(
    "defect", ["unknown_project", "invalid_source", "extra_field", "bad_json", "duplicate_key"]
)
async def test_failed_method_output_is_retained_without_committing_or_retrying(settings, defect):
    def bad(request):
        answer = respond(request)
        stage = request.metadata["objective"]
        data = json.loads(answer.content)
        if stage == "RealMem route" and defect == "unknown_project":
            data = {"project_ids": ["hidden-project-label-1"], "new_project_title": None}
        if stage == "RealMem update":
            if defect == "invalid_source":
                data["changes"][0]["source_refs"] = ["s9999:t0001"]
            elif defect == "extra_field":
                data["hidden_answer"] = "incorrect schema"
            elif defect == "bad_json":
                return LLMResponse(content="not JSON")
            elif defect == "duplicate_key":
                data["changes"].append(data["changes"][0])
        return LLMResponse(content=json.dumps(data))

    episode = Episode.from_dict(fixture())
    provider = MockProvider(responder=bad)
    async with AgentRuntime(method_settings(settings), provider=provider) as app:
        method = ProjectReuse(app, episode)
        with pytest.raises((MethodFailure, ValidationError)):
            await method.process(episode.events[0])
        state = await method.state()
        assert state["cursor"] == 0 and not state["projects"]
        before = len(provider.requests)
        with pytest.raises(MethodFailure, match="Previous failure"):
            await method.process(episode.events[0])
        report = await method.report()
        assert len(provider.requests) == before and not report["complete"]
        assert report["events"][0]["status"] == "failed"
        assert not await app.store.query("SELECT * FROM realmem_sources")


async def test_answer_cannot_cite_unseen_sources(settings):
    def bad(request):
        value = respond(request)
        if request.metadata["objective"] == "RealMem answer":
            data = json.loads(value.content)
            data["source_refs"] = ["s9999:t0001"]
            return LLMResponse(content=json.dumps(data))
        return value

    episode = Episode.from_dict(fixture())
    async with AgentRuntime(method_settings(settings), provider=MockProvider(responder=bad)) as app:
        method = ProjectReuse(app, episode)
        await method.process(episode.events[0])
        await method.process(episode.events[1])
        with pytest.raises(MethodFailure, match="outside"):
            await method.process(episode.events[2])
        assert (await method.state())["completed_session"] == 2


async def test_shared_changes_and_explicit_deletions_keep_audit_versions(settings):
    def changing(request):
        value = respond(request)
        if request.metadata["objective"] == "RealMem update":
            data = json.loads(value.content)
            turns = payload(request)["new_dialogue"]["turns"]
            ref = turns[0]["source_ref"]
            if ref.startswith("s0001"):
                data["changes"].append(
                    dict(
                        scope="shared",
                        key="constraint",
                        operation="set",
                        value="fixture shared value",
                        source_refs=[ref],
                    )
                )
            if ref.startswith("s0003"):
                data["changes"].append(
                    dict(
                        scope="shared",
                        key="constraint",
                        operation="delete",
                        value=None,
                        source_refs=[ref],
                    )
                )
            return LLMResponse(content=json.dumps(data))
        return value

    episode = Episode.from_dict(fixture())
    async with AgentRuntime(
        method_settings(settings), provider=MockProvider(responder=changing)
    ) as app:
        report = await ProjectReuse(app, episode).run()
        q = [r for r in report["results"] if r["kind"] == "query"]
        assert "constraint" in q[0]["supplied_memory"]["shared"]
        assert "constraint" not in q[2]["supplied_memory"]["shared"]
        tombstone = report["state"]["shared"]["constraint"]
        assert tombstone["deleted"] and tombstone["version"] == 2


def test_durable_meter_preserves_unknown_request_reservation_across_restart(tmp_path):
    path = tmp_path / "meter.json"
    request = SimpleNamespace(metadata={"run_id": "r", "session_id": "s"})
    meter = DurableMeter(path, 1, 1000)
    meter.reserve(request, "sample", {"messages": [], "max_tokens": 20})
    restored = DurableMeter(path, 1, 1000, resume=True)
    assert restored.accounted_tokens > 20 and len(restored.requests) == 1
    with pytest.raises(BudgetExceeded):
        restored.reserve(request, "sample", {"messages": [], "max_tokens": 20})
    with pytest.raises(ValueError, match="caps"):
        DurableMeter(path, 2, 1000, resume=True)


def test_qa_export_refuses_duplicate_question_overwrite():
    record = dict(
        kind="query",
        question="same",
        query_id="a",
        generated_answer="x",
        supplied_memory={"projects": {}, "shared": {}},
    )
    with pytest.raises(ValueError, match="duplicate"):
        generation_results({"results": [record, record]}, Episode.from_dict(fixture()))


async def test_cli_rejects_changed_condition_before_recovering_pending_inference(
    settings, tmp_path
):
    episode = Episode.from_dict(fixture())
    config = method_settings(settings)
    config.storage = StorageConfig(
        database_path=tmp_path / "state.sqlite3",
        workspace_path=tmp_path / "workspaces",
        artifact_path=tmp_path / "artifacts",
    )
    runtime = AgentRuntime(config, provider=MockProvider(responder=respond))
    runtime.coordinator.closing = True
    async with runtime as app:
        await ProjectReuse(app, episode).initialize()
        session = await app.create_session("pending inference", permissions=set())
        pending = await app.send(session.id, "must not be dispatched on a mismatched resume")
        assert (await app.store.run(pending.id)).status == "QUEUED"
    provider = MockProvider(responder=respond)
    args = SimpleNamespace(output=tmp_path, mode="shared_worker", demo=True)
    with pytest.raises(ValueError, match="different"):
        await execute(args, settings, episode, lambda _: provider)
    assert not provider.requests


def test_empty_historical_assistant_preserves_source_positions():
    data = fixture()
    data["dialogues"][0]["dialogue_turns"].insert(
        0, dict(speaker="Assistant", content="", is_query=False)
    )
    turns = Episode.from_dict(data).events[0].payload["turns"]
    assert turns[0]["content"] == "" and turns[1]["source_ref"] == "s0001:t0002"
