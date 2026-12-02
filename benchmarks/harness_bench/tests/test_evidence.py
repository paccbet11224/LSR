import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmarks.harness_bench.common import read_json, write_json
from benchmarks.harness_bench.grading import parse_result
from benchmarks.harness_bench.report import report
from benchmarks.harness_bench.runner import settings_for
from benchmarks.harness_bench.task_selection import select, validate_manifest
from benchmarks.harness_bench.trace_export import provider_intervals
from benchmarks.harness_bench.upstream import install, load

from .test_protocol import BUDGET, CHECKOUT


def test_identical_nontreatment_settings_across_profiles(tmp_path):
    a = settings_for(BUDGET, "lsr_v1", tmp_path / "a", "same-model").model_dump()
    b = settings_for(BUDGET, "lsr_v2", tmp_path / "b", "same-model").model_dump()
    for d in [a, b]:
        for k in ["profile", "storage", "feature_flags"]:
            d.pop(k)
    assert a == b


def test_manifest_tamper_is_rejected():
    if not CHECKOUT.exists():
        pytest.skip("Pinned upstream unavailable")
    manifest = select(CHECKOUT, 4, 42)
    validate_manifest(manifest, CHECKOUT)
    manifest["seed"] = 43
    with pytest.raises(ValueError, match="identity"):
        validate_manifest(manifest, CHECKOUT)


@pytest.mark.parametrize("score", [float("nan"), -1, 1.1, True, "1"])
def test_invalid_official_score_is_not_silently_accepted(tmp_path, score):
    write_json(tmp_path / "r.json", {"outcome_score": score})
    with pytest.raises(ValueError):
        parse_result(tmp_path / "r.json")


def test_timeout_keeps_partial_official_credit(tmp_path):
    write_json(
        tmp_path / "r.json",
        {
            "outcome_score": 0.6,
            "status": "timeout",
            "task_success": False,
            "oracle": {"checks": [{"pass": True}]},
        },
    )
    parsed = parse_result(tmp_path / "r.json")
    assert parsed["official_score"] == 0.6 and parsed["terminal_status"] == "timeout"
    assert parsed["threshold_success"] is False


def test_provider_concurrency_uses_http_boundary_not_nested_runtime(tmp_path):
    path = tmp_path / "transactions.jsonl"
    rows = [
        {"started_epoch": 0, "finished_epoch": 4, "outcome": "completed", "complete": True},
        {"started_epoch": 1, "finished_epoch": 3, "outcome": "completed", "complete": True},
        {
            "started_epoch": 1,
            "finished_epoch": 5,
            "outcome": "local_turn_limit_rejection",
            "complete": True,
        },
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    metrics = provider_intervals(path, 4)
    assert metrics["peak_concurrent_llm_requests"] == 2
    assert metrics["average_llm_transport_concurrency"] == 1.5


def test_oci_registration_and_trusted_grader_invocation(tmp_path):
    if not CHECKOUT.exists():
        pytest.skip("Pinned upstream unavailable")
    load(CHECKOUT)
    calls = []

    def grade(**kwargs):
        calls.append(kwargs)
        return {"outcome_score": 0.6}

    fake = SimpleNamespace(
        render_harness_config=lambda *a, **k: "original",
        run_grader=grade,
        run_contract_round=lambda **kw: None,
    )
    settings = settings_for(BUDGET, "lsr_v2", tmp_path / "runtime", "fixed-model")
    install(
        fake,
        settings,
        image="image@sha256:pinned",
        cap_tokens=50000,
        cap_cost=None,
        maximum_rate=None,
    )
    payload = json.loads(
        fake.render_harness_config(
            SimpleNamespace(harness_id="lsr"),
            base_url="http://proxy/v1",
            model="fixed-model",
            temperature=0,
            max_tokens=512,
        )
    )
    assert payload["max_total_tokens"] == 50000
    assert payload["settings"]["llm"]["base_url"] == "http://proxy/v1"
    assert "secret" not in json.dumps(payload)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    assert fake.run_grader(workspace=workspace)["outcome_score"] == 0.6
    assert calls[0]["workspace"] == workspace
    assert read_json(tmp_path / "grading-timing.json")["grading_latency"] >= 0


def test_report_generation_with_no_model_evidence_is_explicit(tmp_path):
    write_json(
        tmp_path / "benchmark_version.json",
        {
            "benchmark_commit": "pinned",
            "task_suite": "standard274",
            "benchmark_repository": "official",
            "task_set_lock_hash": "lock",
            "task_ids": [],
        },
    )
    write_json(
        tmp_path / "environment_manifest.json",
        {"python": "3.12", "platform": "test", "docker_server": None},
    )
    result = report(tmp_path)
    assert result["real_trials"] == result["mock_trials"] == 0
    text = Path(result["report"]).read_text(encoding="utf-8")
    assert "0 real-model trials" in text
    assert "Unknown; no real paired latency evidence" in text
    assert read_json(tmp_path / "results/aggregate_results.json") == {}
