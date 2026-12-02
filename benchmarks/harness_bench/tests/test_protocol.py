import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest

from benchmarks.harness_bench import PINNED_COMMIT
from benchmarks.harness_bench.adapter import execute
from benchmarks.harness_bench.budget import AttemptMeter
from benchmarks.harness_bench.common import read_json, write_json
from benchmarks.harness_bench.environment import Execute, TrialTools
from benchmarks.harness_bench.grading import parse_result
from benchmarks.harness_bench.metrics import aggregate, classify, pareto
from benchmarks.harness_bench.profiles import ABLATIONS, PROFILES, resolve
from benchmarks.harness_bench.runner import authorize, mock_provider, run, schedule, settings_for
from benchmarks.harness_bench.statistics import bootstrap, paired
from benchmarks.harness_bench.task_selection import catalog, freeze, select
from lsr.errors import BudgetExceeded, PermissionDenied
from lsr.models import LLMResponse, ToolCall, Usage
from lsr.providers.mock import MockProvider
from lsr.tracing import analyze, union_duration

ROOT = Path(__file__).resolve().parents[3]
CHECKOUT = ROOT / f".cache/harness-bench/harness-bench-{PINNED_COMMIT}"
BUDGET = read_json(ROOT / "benchmarks/harness_bench/budget.mock.json")


@pytest.fixture
def config():
    return json.loads(json.dumps(BUDGET))


@pytest.mark.parametrize("profile", PROFILES)
def test_five_profiles_are_actual_runtime_features(profile):
    resolved = resolve(profile)
    assert resolved["profile"] == profile
    assert resolved["features"]["delegation"] == (profile not in PROFILES[:2])
    assert resolved["features"]["parallel_sessions"] == (profile in {"lsr_v1", "lsr_v2"})


@pytest.mark.parametrize("name", list(ABLATIONS)[1:])
def test_each_ablation_changes_exactly_one_existing_component(name):
    full, changed = resolve("E0")["features"], resolve(name)["features"]
    assert sum(full[k] != changed[k] for k in full) == 1
    assert changed["rate_limit_aware"]


def test_selection_deterministic_stratified_and_disjoint():
    if not CHECKOUT.exists():
        pytest.skip("Pinned upstream not downloaded")
    a, b = select(CHECKOUT, 24, 42), select(CHECKOUT, 24, 42)
    assert a == b
    assert a != select(CHECKOUT, 24, 43)
    assert not {t["task_id"] for t in a["tasks"]} & {t["task_id"] for t in a["development_tasks"]}
    assert all(
        sum(t["task_family"] == family for t in a["tasks"]) == 6
        for family in {t["task_family"] for t in a["tasks"]}
    )
    accepted, excluded = catalog(CHECKOUT)
    assert len(accepted) + len(excluded) == 274
    assert all(r["reasons"] for r in excluded)


def test_frozen_manifest_cannot_be_replaced(tmp_path):
    freeze(tmp_path / "m.json", {"a": 1})
    with pytest.raises(ValueError):
        freeze(tmp_path / "m.json", {"a": 2})


def test_paired_schedule_same_tasks_all_profiles_and_seed():
    tasks = [{"task_id": str(i)} for i in range(8)]
    order = schedule(tasks, PROFILES, 3, 42)
    assert order == schedule(tasks, PROFILES, 3, 42)
    assert len(order) == 8 * 5 * 3
    assert all(
        {e["task"]["task_id"] for e in order if e["profile"] == p} == {str(i) for i in range(8)}
        for p in PROFILES
    )


@pytest.mark.parametrize(
    "path", ["../hidden/tests.py", "D:/answers", "../../other-trial", "/hidden/oracle.py"]
)
def test_workspace_escape_denied(tmp_path, path):
    tools = TrialTools(tmp_path / "workspace")
    with pytest.raises(PermissionDenied):
        tools.path(path)


def test_host_terminal_cannot_be_enabled(tmp_path):
    with pytest.raises(PermissionDenied):
        TrialTools(tmp_path, terminal=True)


@pytest.mark.asyncio
async def test_terminal_without_oci_is_denied(tmp_path):
    tools = TrialTools(tmp_path)
    with pytest.raises(PermissionDenied):
        await tools.execute(None, Execute(command="echo should-not-run"))


def test_attempt_tokens_and_cost_reserved_across_children():
    meter = AttemptMeter(120, 50, 10, 0.0012, 10)
    parent, child = meter.reserve(), meter.reserve()
    with pytest.raises(BudgetExceeded):
        meter.reserve()
    meter.settle(parent, 10)
    meter.settle(child, 10)
    assert meter.consumed == 20
    meter.reserve()
    assert meter.consumed == 80


def test_cost_limit_blocks_before_http_and_unknown_usage_stays_reserved():
    meter = AttemptMeter(10000, 50, 10, 0.0005, 10)
    with pytest.raises(BudgetExceeded):
        meter.reserve()
    meter = AttemptMeter(60, 50, 10)
    meter.reserve()
    assert meter.consumed == 60
    with pytest.raises(BudgetExceeded):
        meter.reserve()


def test_real_provider_requires_explicit_model_budget(config):
    with pytest.raises(ValueError, match="authorization"):
        authorize(config, "openai", "expensive-model")


@pytest.mark.asyncio
async def test_runtime_input_artifacts_fresh_memory_and_completion(tmp_path, config):
    namespaces = []
    for i in range(2):
        directory = tmp_path / str(i)
        workspace = directory / "workspace"
        workspace.mkdir(parents=True)
        (workspace / "input.txt").write_text("public input")
        settings = settings_for(config, "lsr_v2", directory / "runtime", "mock-model")
        result = await execute(
            "Inspect the authorized workspace",
            settings,
            workspace,
            directory / "lsr",
            mock_provider(),
        )
        assert result["completed"] and result["succeeded"]
        assert result["artifacts"][0]["name"] == "mock-adapter-probe"
        assert result["end_to_end_latency"] > 0
        assert (directory / "lsr/workspace-artifacts.json").exists()
        namespaces.append(result["memory_namespace"])
    assert len(set(namespaces)) == 2


@pytest.mark.asyncio
async def test_child_usage_and_real_completion_are_in_task_scope(tmp_path, config):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    steps = {}

    async def responder(req):
        rid = req.metadata["run_id"]
        i = steps.get(rid, 0)
        steps[rid] = i + 1
        instruction = next(m["content"] for m in reversed(req.messages) if m["role"] == "user")
        if instruction == "parent" and i == 0:
            return LLMResponse(
                tool_calls=[ToolCall(name="session_spawn", arguments={"objective": "child"})],
                usage=Usage(input_tokens=3, output_tokens=2, total_tokens=5),
            )
        if instruction == "child":
            await asyncio.sleep(0.05)
            return LLMResponse(
                content="child-done", usage=Usage(input_tokens=7, output_tokens=3, total_tokens=10)
            )
        return LLMResponse(
            content="parent-done", usage=Usage(input_tokens=2, output_tokens=1, total_tokens=3)
        )

    settings = settings_for(config, "lsr_v2", tmp_path / "runtime", "mock-model")
    result = await execute(
        "parent", settings, workspace, tmp_path / "lsr", MockProvider(responder=responder)
    )
    assert len(result["runs"]) == 2
    assert all(r["status"] == "SUCCEEDED" for r in result["runs"])
    assert result["usage"]["total_tokens"] == 18
    assert result["end_to_end_latency"] >= 0.05


@pytest.mark.asyncio
async def test_timeout_cancels_and_exports_trace(tmp_path, config):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    settings = settings_for(config, "lsr_v2", tmp_path / "runtime", "mock-model")
    settings.budget.timeout_seconds = 0.05
    result = await execute("slow", settings, workspace, tmp_path / "lsr", MockProvider(delay=1))
    assert result["timed_out"] or not result["succeeded"]
    assert (tmp_path / "lsr/lsr-trace.jsonl").exists()
    assert all(r["status"] in {"FAILED", "CANCELLED"} for r in result["runs"])


def trial(profile, task, score, latency, repetition=0):
    return {
        "trial_id": f"{task}-{profile}",
        "task_id": task,
        "repetition": repetition,
        "profile": profile,
        "official_score": score,
        "full_credit": score == 1,
        "threshold_success": score >= 0.8,
        "end_to_end_latency": latency,
        "total_tokens": 100,
        "api_cost": None,
        "evidence_kind": "official_model_trial",
        "terminal_status": "completed",
        "failure_category": None,
    }


def test_failure_rows_stay_in_quality_denominator():
    rows = [trial("a", "ok", 1, 10), trial("a", "fail", 0, 1)]
    rows[1].update(terminal_status="timeout", failure_category="TIMEOUT")
    result = aggregate(rows)["a"]
    assert result["mean_official_score"] == 0.5
    assert result["timeout_rate"] == 0.5
    assert result["mean_latency"] == 5.5
    assert result["mean_api_cost"] is None


def test_mock_score_never_enters_official_quality():
    row = trial("a", "fixture", 1, 1)
    row["evidence_kind"] = "mock_adapter_probe"
    assert aggregate([row])["a"]["mean_official_score"] is None
    assert paired([row], "a", "b")["score_difference"]["n_tasks"] == 0


def test_cluster_bootstrap_does_not_count_repetitions_as_independent_tasks():
    rows = [
        trial(p, "task", 1 if p == "b" else 0.8, 5 if p == "b" else 10, rep)
        for rep in range(3)
        for p in ["a", "b"]
    ]
    result = paired(rows, "a", "b", iterations=100)
    assert result["score_difference"]["n_tasks"] == 1
    assert result["speedup"]["estimate"] == 2
    assert result["pilot_caution"] and not result["non_inferiority_supported"]
    assert result["score_difference"]["estimate"] == pytest.approx(0.2)


def test_fast_failure_is_excluded_from_speedup_but_retained_for_score():
    rows = [trial("a", "t", 1, 10), trial("b", "t", 0, 1)]
    result = paired(rows, "a", "b", iterations=100)
    assert result["speedup"]["n_tasks"] == 0
    assert result["score_difference"]["estimate"] == -1


def test_bootstrap_reproducible_and_pareto_not_fastest_only():
    assert bootstrap({"a": 1, "b": 3}, 100, 42) == bootstrap({"a": 1, "b": 3}, 100, 42)
    rows = [trial("a", "t", 1, 10), trial("b", "t", 0.5, 1), trial("c", "t", 0.5, 12)]
    assert set(pareto(rows)) == {"t-a", "t-b"}


def test_nested_intervals_are_not_summed_as_walltime():
    assert union_duration([(0, 5), (1, 4)]) == 5
    assert analyze([])["wall_seconds"] == 0


@pytest.mark.parametrize(
    "status,expected",
    [
        ("timeout", "TIMEOUT"),
        ("model_error", "MODEL_FAILURE"),
        ("infrastructure_error", "ENVIRONMENT_FAILURE"),
        ("completed", None),
    ],
)
def test_failure_classification(status, expected):
    assert classify(status) == expected


def test_real_fixture_grader_with_official_case_aggregation(tmp_path):
    if not CHECKOUT.exists():
        pytest.skip("Pinned upstream unavailable")
    sys.path.insert(0, str(CHECKOUT / "src"))
    from harnessbench.grading.outcome_cases import score_workspace_from_cases

    definition = {
        "schema_version": 2,
        "task_id": "adapter-fixture",
        "pass_threshold": 0.8,
        "cases": [
            {
                "id": "sum",
                "title": "Correct sum",
                "description": "Sum all input amounts",
                "weight": 0.4,
                "core": True,
            },
            {
                "id": "count",
                "title": "Correct count",
                "description": "Count all input amounts",
                "weight": 0.4,
                "core": True,
            },
            {
                "id": "receipt",
                "title": "Verification receipt",
                "description": "Durable verification flag",
                "weight": 0.2,
                "core": False,
            },
        ],
    }
    write_json(tmp_path / "input.json", {"amounts": [8, -3, 12]})
    fixture = Path(__file__).parent / "fixtures/grade_fixture.py"
    for answer, expected in [
        ({"sum": 17, "count": 3, "verified": True}, 1),
        ({"sum": 999, "count": 3, "verified": True}, 0.6),
        ({}, 0),
    ]:
        write_json(tmp_path / "result.json", answer)
        result = subprocess.run(
            [sys.executable, str(fixture), str(tmp_path)],
            capture_output=True,
            text=True,
            check=True,
        )
        observations = json.loads(result.stdout)
        grade = score_workspace_from_cases(
            tmp_path,
            manifest=definition,
            evaluate_cases=lambda _, observations=observations: observations,
        )
        assert grade["outcome_score"] == expected
        write_json(
            tmp_path / "official.json",
            {
                "outcome_score": grade["outcome_score"],
                "oracle": grade,
                "task_success": grade["task_success"],
                "status": "completed",
            },
        )
        parsed = parse_result(tmp_path / "official.json")
        assert parsed["official_score"] == expected
        assert parsed["full_credit"] == (expected == 1)


@pytest.mark.asyncio
async def test_runner_worker_budget_and_resume(tmp_path, config):
    if not CHECKOUT.exists():
        pytest.skip("Pinned upstream unavailable")
    manifest = select(CHECKOUT, 4, 42)
    write_json(
        tmp_path / "benchmark_version.json",
        {"benchmark_commit": PINNED_COMMIT, "task_suite": "standard274"},
    )
    with pytest.raises(ValueError, match="workers"):
        await run(CHECKOUT, tmp_path, manifest, ["lsr_v2"], 1, 42, config, workers=2)
    first = await run(CHECKOUT, tmp_path, manifest, ["lsr_v2"], 1, 42, config, smoke=True)
    second = await run(
        CHECKOUT, tmp_path, manifest, ["lsr_v2"], 1, 42, config, smoke=True, resume=True
    )
    assert first["records"] == second["records"]
    assert len(list(tmp_path.glob("trials/*/*/*/record.json"))) == 4
    with pytest.raises(ValueError, match="already attempted"):
        await run(CHECKOUT, tmp_path, manifest, ["lsr_v2"], 1, 42, config, smoke=True)
    config["per_task_tokens"] += 1
    with pytest.raises(ValueError, match="identical"):
        await run(CHECKOUT, tmp_path, manifest, ["lsr_v2"], 1, 42, config, smoke=True, resume=True)
