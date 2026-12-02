"""Evaluation protocol tests never call a paid provider."""

import json

import pytest

from benchmarks.real_cases import SCENARIOS, audit, calculate, fixture, score
from benchmarks.real_compare import Meter, matched_settings
from lsr.errors import BudgetExceeded
from lsr.models import LLMRequest


def test_matched_profiles_preserve_every_non_treatment_setting(settings, tmp_path):
    a = matched_settings(settings, "lsr_v1", tmp_path / "a").model_dump()
    b = matched_settings(settings, "lsr_v2", tmp_path / "b").model_dump()
    for config in [a, b]:
        config.pop("profile")
        config.pop("storage")
    assert a == b


def test_real_session_conditions_only_change_delegation_and_session_parallelism(settings, tmp_path):
    single = matched_settings(settings, "single_session", tmp_path / "single")
    multi = matched_settings(settings, "multi_session", tmp_path / "multi")
    a, b = single.model_dump(), multi.model_dump()
    for config in (a, b):
        config.pop("storage")
        config.pop("feature_flags")
    assert a == b
    before, after = single.resolved_features(), multi.resolved_features()
    assert {k for k in type(before).model_fields if getattr(before, k) != getattr(after, k)} == {
        "delegation",
        "parallel_sessions",
    }
    assert before.parallelism_skill and after.parallelism_skill
    assert before.parallel_tool_calls and after.parallel_tool_calls


def test_real_summary_supports_session_condition_names():
    from benchmarks.real_compare import summary

    rows = [
        dict(
            scenario="direct",
            profile=profile,
            latency_seconds=1.0,
            task_success=True,
            execution_succeeded=True,
            quality={"score": 1.0},
            http_calls=1,
            provider_tokens=100,
            observed_llm_peak=1,
        )
        for profile in ["single_session", "multi_session"]
    ]
    assert {row["profile"] for row in summary(rows)} == {"single_session", "multi_session"}


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_independent_oracle_scores_exact_results(scenario):
    data = fixture(1234)
    cases = [audit(data[c]["events"], c) for c in ["north", "central", "south"]]
    if scenario == "direct":
        result = {"answer": 372}
    elif scenario == "recovery":
        result = cases[0]
    elif scenario == "dependency_chain":
        net = cases[0]["net_cents"]
        reserve = (net * 7 + 99) // 100
        available = net - reserve
        result = dict(
            net_cents=net,
            reserve_cents=reserve,
            ops_cents=available // 2,
            sales_cents=available * 3 // 10,
            research_cents=available - available // 2 - available * 3 // 10,
        )
    else:
        result = {"cases": cases, "grand_total_cents": sum(c["net_cents"] for c in cases)}
    assert score(scenario, json.dumps(result), data)["correct"]
    assert not score(scenario, "{}", data)["correct"]


@pytest.mark.parametrize(
    "bad", ["not JSON", "[]", '{"cases":[{"case_id":{}}]}', '{"cases":null}', '{"cases":[null]}']
)
def test_malformed_output_is_scored_not_crashed(bad):
    assert not score("parallel_sessions", bad, fixture(1))["correct"]


def test_audit_rules_have_independent_known_boundary_examples():
    rows = [
        dict(event_id="sale", kind="SALE", status="settled", qty=3, unit_cents=125),
        dict(event_id="sale", kind="SALE", status="settled", qty=99, unit_cents=1),
        dict(event_id="refund", kind="REFUND", sale_id="sale", qty=1),
        dict(event_id="excess", kind="REFUND", sale_id="sale", qty=3),
    ]
    assert audit(rows, "tiny") == dict(
        case_id="tiny",
        net_cents=250,
        net_units=2,
        accepted_sales=1,
        flags=["duplicate:sale", "excess_refund:excess"],
    )


@pytest.mark.parametrize("bad", ['__import__("os")', "2**100000", "1/2", "[1]", "True", "0//0"])
def test_calculator_rejects_unsafe_or_unsupported_expressions(bad):
    with pytest.raises((ValueError, ZeroDivisionError)):
        calculate(bad)


def test_shared_meter_bounds_requests_before_network():
    meter = Meter(1, 10000)
    request = LLMRequest(model="fixture", messages=[], metadata={"run_id": "r"})
    meter.reserve(request, "first", {"messages": [], "max_tokens": 10})
    with pytest.raises(BudgetExceeded):
        meter.reserve(request, "second", {"messages": [], "max_tokens": 10})
    assert len(meter.requests) == 1 and meter.exhausted


@pytest.mark.parametrize("reason", ["length", "content_filter"])
async def test_incomplete_provider_tool_batch_cannot_execute_side_effects(settings, reason):
    from lsr import AgentRuntime
    from lsr.models import LLMResponse, ToolCall
    from lsr.providers.mock import MockProvider

    provider = MockProvider(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="file_write",
                        arguments={"path": "must-not-exist.txt", "content": "incomplete batch"},
                    )
                ],
                finish_reason=reason,
            )
        ]
    )
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("incomplete provider batch")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
        result = await app.store.run(run.id)
        assert result.status == "FAILED" and result.error["code"] == "conflict"
        assert not app.workspace.resolve(session.workspace_id, "must-not-exist.txt").exists()
        assert not await app.store.query("SELECT * FROM tool_calls")
        assert result.usage.llm_calls == 1


@pytest.mark.parametrize(
    "cache_fields",
    [{"prompt_tokens_details": {"cached_tokens": 3}}, {"prompt_cache_hit_tokens": 3}],
)
async def test_real_provider_cache_usage_variants_and_served_model(
    settings, monkeypatch, cache_fields
):
    import httpx

    from lsr.providers.openai_compatible import OpenAICompatibleProvider

    monkeypatch.setenv(settings.llm.api_key_env, "fixture-secret")

    def handle(request):
        return httpx.Response(
            200,
            json={
                "model": "served-fixture-model",
                "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 2,
                    "total_tokens": 7,
                    **cache_fields,
                },
            },
        )

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handle), base_url="https://fixture.invalid/v1/"
    )
    provider = OpenAICompatibleProvider(settings.llm, client=client)
    try:
        result = await provider.generate(
            LLMRequest(model="requested-model", messages=[{"role": "user", "content": "fixture"}])
        )
        assert result.usage.cached_tokens == 3
        assert result.provider_metadata["served_model"] == "served-fixture-model"
    finally:
        await provider.close()


@pytest.mark.parametrize("mode", [None, "json_object"])
async def test_json_output_is_explicit_provider_configuration(settings, monkeypatch, mode):
    import httpx

    from lsr.providers.openai_compatible import OpenAICompatibleProvider

    monkeypatch.setenv(settings.llm.api_key_env, "fixture-secret")
    settings.llm.response_format = mode

    def handle(request):
        body = json.loads(request.content)
        if mode is None:
            assert "response_format" not in body
        else:
            assert body["response_format"] == {"type": "json_object"}
        assert body["messages"] == [{"role": "user", "content": "Return JSON"}]
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]},
        )

    provider = OpenAICompatibleProvider(
        settings.llm,
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(handle), base_url="https://fixture.invalid/v1/"
        ),
    )
    try:
        response = await provider.generate(
            LLMRequest(model="fixture", messages=[{"role": "user", "content": "Return JSON"}])
        )
        assert response.content == "{}"
    finally:
        await provider.close()


@pytest.mark.parametrize("bad_format", [False, True])
async def test_connection_probe_respects_explicit_json_contract(settings, bad_format):
    from lsr.connection_check import verify_connection
    from lsr.models import LLMResponse, ToolCall

    settings.llm.response_format = "json_object"

    class Probe:
        calls = 0

        async def generate(self, request):
            self.calls += 1
            assert "JSON" in request.messages[0]["content"]
            if self.calls == 1:
                return LLMResponse(
                    content=(
                        "LSR_CONNECTION_OK" if bad_format else '{"status":"LSR_CONNECTION_OK"}'
                    )
                )
            if self.calls == 2:
                nonce = request.tools[0]["function"]["parameters"]["properties"]["nonce"]["enum"][0]
                return LLMResponse(
                    tool_calls=[ToolCall(name="lsr_connection_probe", arguments={"nonce": nonce})],
                    finish_reason="tool_calls",
                )
            return LLMResponse(content='{"status":"LSR_TOOL_OK"}')

        async def close(self):
            pass

    def factory(config):
        assert config.response_format == "json_object"
        return Probe()

    result = await verify_connection(settings, provider_factory=factory)
    assert result.success is not bad_format
    assert result.calls == (1 if bad_format else 3)


@pytest.mark.parametrize(
    "text,strict,correct",
    [
        ('{"answer":372}', True, True),
        ('Here is the answer:\n```json\n{"answer":372}\n```', False, True),
        ('Answer: {"answer":0}', False, False),
        ('{"answer":372} then {"answer":0}', False, False),
        ('```json\n{"answer":372}\n```\nActually {"answer":0}', False, False),
    ],
)
def test_factual_quality_is_separate_from_format_without_cherry_picking(text, strict, correct):
    from benchmarks.real_grade import factual_grade

    result = factual_grade("direct", text, fixture(1))
    assert result["strict_json"] == strict
    assert result["correct"] == correct


async def test_delegation_context_does_not_copy_undeclared_parent_objective(settings):
    from lsr import AgentRuntime
    from lsr.models import RunStatus
    from lsr.providers.mock import MockProvider
    from lsr.rpc import schemas as s
    from tests.helpers import context, status

    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        parent = await app.create_session("PARENT-ONLY-DETAIL " + "context " * 400)
        root = await app.send(parent.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        child = await app.rpc.session_spawn(
            context(app, parent, root), s.Spawn(objective="small independent task")
        )
        session = await app.store.session(child["session_id"])
        contract = session.context["delegation_contract"]
        assert contract["global_objective"] == ""
        assert contract["parent_objective_ref"] == {"session_id": parent.id, "run_id": root.id}
        assert "PARENT-ONLY-DETAIL" not in json.dumps(session.context)


async def test_explicit_global_goal_and_constraints_still_flow_to_descendants(settings):
    from lsr import AgentRuntime
    from lsr.models import RunStatus
    from lsr.providers.mock import MockProvider
    from lsr.rpc import schemas as s
    from tests.helpers import context, status

    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        parent = await app.create_session("parent")
        root = await app.send(parent.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        child = await app.rpc.session_spawn(
            context(app, parent, root),
            s.Spawn(
                objective="child",
                global_objective="preserve this global goal",
                constraints=["essential constraint"],
            ),
        )
        csession, crun = (
            await app.store.session(child["session_id"]),
            await app.store.run(child["run_id"]),
        )
        grandchild = await app.rpc.session_spawn(
            context(app, csession, crun),
            s.Spawn(objective="grandchild", constraints=["local constraint"]),
        )
        contract = (await app.store.session(grandchild["session_id"])).context[
            "delegation_contract"
        ]
        assert contract["global_objective"] == "preserve this global goal"
        assert contract["constraints"] == ["essential constraint", "local constraint"]


async def test_anonymous_batch_labels_are_stable_unique_and_keep_explicit_dependencies(settings):
    from dataclasses import replace

    from lsr import AgentRuntime
    from lsr.models import RunStatus
    from lsr.providers.mock import MockProvider
    from lsr.rpc import schemas as s
    from tests.helpers import context, status

    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        parent = await app.create_session("parent")
        root = await app.send(parent.id, "go")
        await status(app, root.id, {RunStatus.RUNNING})
        ctx = context(app, parent, root)
        args = s.SpawnBatch(
            items=[
                s.Spawn(objective="independent"),
                s.Spawn(client_ref="item-1", objective="upstream"),
                s.Spawn(objective="downstream", depends_on=["item-1"]),
            ],
            idempotency_key="anonymous-batch",
        )
        first = await app.rpc.session_spawn_batch(ctx, args)
        replay = await app.rpc.session_spawn_batch(replace(ctx, call_id="another"), args)
        assert first == replay
        items = first["items"]
        assert len({i["client_ref"] for i in items}) == 3
        assert items[0]["client_ref"] != "item-1"
        assert items[1]["client_ref"] == "item-1"
        assert (await app.store.run(items[2]["run_id"])).depends_on == [items[1]["run_id"]]
        assert len(await app.store.query("SELECT * FROM sessions")) == 4
        assert (await app.store.run(root.id)).usage.child_sessions_created == 3
