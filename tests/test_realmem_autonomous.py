import asyncio
import json

import pytest

from benchmarks.realmem.autonomous import (
    CONDITIONS,
    ROOT_OBJECTIVE,
    AutonomousEpisode,
    Read,
    Search,
    configured,
)
from benchmarks.realmem.journal import JournalMeter
from benchmarks.realmem.protocol import Episode
from benchmarks.realmem.quality import compare, grade_one, ground_truth
from lsr import Settings
from lsr.errors import NotFound
from lsr.models import LLMRequest, LLMResponse, ToolCall
from lsr.providers.mock import MockProvider
from lsr.tools.registry import ToolContext


def fixture():
    return {
        "_metadata": {"persona": "HIDDEN_PERSONA"},
        "dialogues": [
            {
                "session_identifier": "HIDDEN_PROJECT",
                "dialogue_turns": [
                    {"speaker": "User", "content": "Trip budget is 1000 CNY."},
                    {
                        "speaker": "Assistant",
                        "content": "Confirmed 1000 CNY.",
                        "memory_used": [{"content": "HIDDEN_LABEL"}],
                    },
                ],
            },
            {
                "dialogue_turns": [
                    {
                        "speaker": "User",
                        "content": "FIRST_QUERY: what is the trip budget?",
                        "is_query": True,
                        "query_id": "q1",
                    },
                    {
                        "speaker": "Assistant",
                        "content": "REFERENCE_ANSWER_1",
                        "memory_used": [{"content": "1000 CNY"}],
                    },
                    {
                        "speaker": "User",
                        "content": "SECOND_QUERY: repeat the trip budget.",
                        "is_query": True,
                        "query_id": "q2",
                    },
                    {"speaker": "Assistant", "content": "REFERENCE_ANSWER_2"},
                    {"speaker": "User", "content": "Change trip budget to 1500 CNY."},
                ]
            },
            {
                "dialogue_turns": [
                    {
                        "speaker": "User",
                        "content": "THIRD_QUERY: current budget?",
                        "is_query": True,
                        "query_id": "q3",
                    },
                    {"speaker": "Assistant", "content": "1500 CNY"},
                ]
            },
        ],
    }


def current(request):
    index = max(i for i, m in enumerate(request.messages) if m["role"] == "user")
    return request.messages[index]["content"], [
        json.loads(m["content"]) for m in request.messages[index + 1 :] if m["role"] == "tool"
    ]


def tool(name, **args):
    return LLMResponse(tool_calls=[ToolCall(name=name, arguments=args)])


@pytest.mark.parametrize("mode", CONDITIONS)
async def test_full_timeline_snapshot_isolation_and_same_source_access(tmp_path, mode):
    episode = Episode.from_dict(fixture())
    requests = []

    async def respond(request):
        requests.append(request)
        raw, results = current(request)
        p = json.loads(raw)
        text = json.dumps(request.messages)
        assert (
            "HIDDEN_PERSONA" not in text
            and "HIDDEN_PROJECT" not in text
            and "HIDDEN_LABEL" not in text
        )
        if p["event"] == "observe":
            return LLMResponse(content='{"status":"observed"}')
        if not results:
            if "SECOND_QUERY" in p["question"]:
                assert "FIRST_QUERY" not in text and "QUERY_POISON" not in text
            assert "REFERENCE_ANSWER" not in text or "THIRD_QUERY" in p["question"]
            return tool("memory_search", query="QUERY_POISON")
        if len(results) == 1:
            assert not results[-1]["data"]["memories"]
            return tool("memory_write", key="QUERY_POISON", content="QUERY_POISON")
        if len(results) == 2:
            return tool("source_read", dialogue=2 if "THIRD_QUERY" in p["question"] else 1)
        assert results[-1]["ok"]
        amount = "1500" if "THIRD_QUERY" in p["question"] else "1000"
        ref = "s0002:t0005" if amount == "1500" else "s0001:t0001"
        return LLMResponse(content=json.dumps(dict(answer=amount, source_refs=[ref])))

    method = AutonomousEpisode(
        Settings(), episode, mode, tmp_path / mode, lambda s, e: MockProvider(responder=respond)
    )
    await method.open()
    try:
        # Tools see only published history, regardless of guessing source indices.
        ctx = ToolContext(
            method.app.agent.id, method.root_id, "none", "none", frozenset({"source:read"})
        )
        with pytest.raises(NotFound):
            await method.app.registry.get("source_read").handler(ctx, Read(dialogue=1))
        reports = [await method.process(e) for e in episode.events]
        assert all(r["root_success"] and r["output_valid"] for r in reports)
        assert [r["answer"] for r in reports if r["kind"] == "query"] == ["1000", "1000", "1500"]
        assert len(await method.app.store.query("SELECT * FROM sessions")) == 1
        assert not await method.app.store.query("SELECT * FROM memories")
        search = await method.app.registry.get("source_search").handler(
            ctx, Search(query="budget", dialogue=2)
        )
        assert search["matches"]
        assert all(int(r["dialogue"]) == 2 for r in search["matches"])
        for r in reports:
            if r["kind"] == "query":
                assert not (
                    tmp_path / mode / "events" / f"{r['ordinal']:05d}" / "state.sqlite3"
                ).exists()
        previous_calls = len(requests)
        assert (await method.process(episode.events[-1])) == reports[-1]
        assert len(requests) == previous_calls
    finally:
        await method.close()


async def test_model_can_delegate_parallel_then_reuse_existing_session(tmp_path):
    raw = fixture()
    raw["dialogues"] = [
        raw["dialogues"][0],
        {"dialogue_turns": [{"speaker": "User", "content": "Continue both projects."}]},
    ]
    ep = Episode.from_dict(raw)
    children = []

    async def respond(request):
        await asyncio.sleep(0.01)
        raw, results = current(request)
        if request.metadata["objective"] != ROOT_OBJECTIVE:
            return LLMResponse(content='{"worker":"done"}')
        p = json.loads(raw)
        if p["dialogue"] == 1:
            if not results:
                return tool(
                    "session_delegate", items=[{"objective": "Work A"}, {"objective": "Work B"}]
                )
            children.extend(
                r["session_id"] for r in results[-1]["data"]["results"]["completed_runs"]
            )
            return LLMResponse(content='{"status":"observed"}')
        if not results:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_send",
                        arguments=dict(session_id=s, message="Continue your project; JSON result."),
                    )
                    for s in children
                ]
            )
        if len(results) == 2:
            return tool("session_wait", run_ids=[r["data"]["run_id"] for r in results])
        return LLMResponse(content='{"status":"observed"}')

    method = AutonomousEpisode(
        Settings(), ep, "multi_session_v2", tmp_path, lambda s, e: MockProvider(responder=respond)
    )
    await method.open()
    try:
        first, second = [await method.process(e) for e in ep.events]
        assert first["root_success"] and second["root_success"], (first, second)
        assert first["delegated_runs"] == second["delegated_runs"] == 2
        assert first["analysis"]["peak_concurrent_runs"] >= 2
        assert second["reuse_calls"] == 2
        assert len(await method.app.store.query("SELECT * FROM sessions")) == 3
    finally:
        await method.close()


async def test_single_context_cannot_delegate_even_if_model_requests_it(tmp_path):
    ep = Episode.from_dict({"dialogues": [fixture()["dialogues"][0]]})
    seen = []

    def respond(request):
        _, results = current(request)
        seen.extend(t["function"]["name"] for t in request.tools)
        if not results:
            return tool("session_delegate", items=[{"objective": "create a child"}])
        assert not results[-1]["ok"]
        return LLMResponse(content='{"status":"observed"}')

    m = AutonomousEpisode(
        Settings(), ep, "single_session", tmp_path, lambda s, e: MockProvider(responder=respond)
    )
    await m.open()
    try:
        r = await m.process(ep.events[0])
        assert r["root_success"] and r["delegated_runs"] == 0
        assert "session_delegate" not in seen and "session_send" not in seen
        assert {"source_search", "memory_write", "source_read"} <= set(seen)
    finally:
        await m.close()


async def test_resume_reuses_outputs_and_rejects_modified_binding_before_inference(tmp_path):
    ep = Episode.from_dict({"dialogues": [fixture()["dialogues"][0]]})
    count = []

    def respond(request):
        count.append(1)
        return LLMResponse(content='{"status":"observed"}')

    def make(identity):
        return AutonomousEpisode(
            Settings(),
            ep,
            "single_session",
            tmp_path,
            lambda s, e: MockProvider(responder=respond),
            identity=identity,
        )

    m = await make("frozen").open()
    original = await m.process(ep.events[0])
    await m.close()
    m = await make("frozen").open()
    assert await m.process(ep.events[0]) == original
    await m.close()
    assert len(count) == 1
    with pytest.raises(ValueError, match="Resume binding"):
        await make("modified").open()
    assert len(count) == 1


def test_accounting_retains_unknown_reservations_and_settlements(tmp_path):
    meter = JournalMeter(tmp_path)
    request = LLMRequest(model="mock", messages=[{"role": "user", "content": "hello"}])
    a = meter.reserve(request, "sample", {"messages": request.messages, "max_tokens": 10})
    b = meter.reserve(request, "sample", {"messages": request.messages, "max_tokens": 10})
    a.update(actual_tokens=12, input_tokens=10, output_tokens=2)
    meter.append(a)
    restored = JournalMeter(tmp_path)
    assert len(restored.requests) == 2
    assert restored.accounted_tokens == 12 + b["reserved_tokens"]
    assert restored.summary()["unknown_usage_requests"] == 1
    assert restored.max_calls is None and restored.max_tokens is None


async def test_blind_upstream_grading_and_invalid_judge_not_silently_scored(tmp_path):
    truths = ground_truth(fixture())
    assert truths["q1"]["memory"] == "1000 CNY"
    assert len(truths) == 3
    provider = MockProvider(
        responder=lambda r: LLMResponse(content='{"score":3,"reason":"all facts"}')
    )
    result = await grade_one(
        provider, "RUBRIC", truths["q1"], "1000", tmp_path / "one.json", "mock", "multi_session_v2"
    )
    assert result["score"] == 3
    assert "multi_session_v2" not in provider.requests[0].messages[0]["content"]
    assert (
        await grade_one(
            provider, "RUBRIC", truths["q1"], "1000", tmp_path / "one.json", "mock", "other"
        )
    ) == result
    assert len(provider.requests) == 1
    bad = MockProvider(responder=lambda r: LLMResponse(content='{"score":99}'))
    result = await grade_one(
        bad, "RUBRIC", truths["q1"], "1000", tmp_path / "bad.json", "mock", "judge"
    )
    assert result["score"] is None and result["error"]


def test_incomplete_runs_cannot_claim_speedup_or_noninferiority():
    score = dict(score=3, answer_present=True, output_valid=True)
    personas = [
        dict(
            complete=False,
            queries=[dict(single_session=score, multi_session_v2=score)],
            timing=dict(single_session=100, multi_session_v2=1),
            query_timing=dict(single_session=10, multi_session_v2=1),
        )
    ]
    result = compare(personas)
    assert result["full_workload_speedup_single_over_v2"] is None
    assert not result["quality_noninferiority_established"]


def test_baseline_has_identical_memory_model_and_source_permissions(tmp_path):
    a, b = [configured(Settings(), mode, tmp_path / mode) for mode in CONDITIONS]
    assert a.agent == b.agent and a.budget == b.budget and a.llm == b.llm
    assert a.runtime == b.runtime


async def test_http_gate_is_shared_across_providers_and_actual_attempts_are_journaled(
    tmp_path, monkeypatch
):
    import httpx

    from benchmarks.realmem.journal import JournalProvider

    monkeypatch.setenv("LSR_API_KEY", "offline-test-key")
    meter = JournalMeter(tmp_path)
    active = maximum = 0

    async def handler(request):
        nonlocal active, maximum
        active += 1
        maximum = max(active, maximum)
        await asyncio.sleep(0.02)
        active -= 1
        return httpx.Response(
            200,
            json={
                "model": "mock",
                "choices": [
                    {"message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12},
            },
        )

    providers = []
    try:
        for i in range(2):
            p = JournalProvider(Settings().llm, meter, str(i))
            await p.client.aclose()
            p.client = httpx.AsyncClient(
                base_url="https://offline.invalid/",
                transport=httpx.MockTransport(handler),
                event_hooks={"request": [p.before_http], "response": [p.after_http]},
            )
            providers.append(p)
        await asyncio.gather(
            *(
                providers[i % 2].generate(
                    LLMRequest(model="mock", messages=[{"role": "user", "content": "hello"}])
                )
                for i in range(8)
            )
        )
        assert maximum == 3
        assert len(meter.requests) == 8
        assert all(r["actual_tokens"] == 12 for r in meter.requests)
        assert any(r["cohort_admission_wait_seconds"] > 0.01 for r in meter.requests)
        assert JournalMeter(tmp_path).summary()["actual_tokens"] == 96
    finally:
        for p in providers:
            await p.close()


def test_one_persona_cannot_establish_statistical_noninferiority():
    score = dict(score=3, answer_present=True, output_valid=True)
    p = dict(
        complete=True,
        queries=[dict(single_session=score, multi_session_v2=score)],
        timing=dict(single_session=100, multi_session_v2=10),
        query_timing=dict(single_session=100, multi_session_v2=10),
    )
    r = compare([p])
    assert r["qa_difference_v2_minus_single"] == 0
    assert not r["quality_noninferiority_established"] and not r["speedup_demonstrated"]
    assert r["qa_difference_cluster_bootstrap_95"] is None
