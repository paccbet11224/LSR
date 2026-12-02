import json

import pytest

from benchmarks.harness_bench.adapter import execute
from benchmarks.harness_bench.common import read_json, write_json
from benchmarks.harness_bench.profiles import SESSION_PROFILES, resolve
from benchmarks.harness_bench.report import report
from benchmarks.harness_bench.runner import settings_for
from benchmarks.harness_bench.trace_export import summarize
from lsr.models import LLMResponse, ToolCall
from lsr.providers.mock import MockProvider

from .test_protocol import BUDGET


def test_session_conditions_only_change_session_capability(tmp_path):
    a, b = [
        settings_for(BUDGET, p, tmp_path / p, "fixed-model").model_dump(mode="json")
        for p in SESSION_PROFILES
    ]
    assert a["profile"] == b["profile"]
    assert a["agent"] == b["agent"]
    for config in (a, b):
        config.pop("storage")
        config.pop("feature_flags")
    assert a == b
    single, multi = [resolve(p)["features"] for p in SESSION_PROFILES]
    assert {k for k in single if single[k] != multi[k]} == {"delegation", "parallel_sessions"}
    assert single["parallel_tool_calls"] and multi["parallel_tool_calls"]
    assert single["rate_limit_aware"] and single["parallelism_skill"]


@pytest.mark.asyncio
@pytest.mark.parametrize("profile", SESSION_PROFILES)
async def test_session_condition_enforced_and_optional_delegation_works(tmp_path, profile):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    seen = {}
    steps = {}

    def responder(request):
        names = {t["function"]["name"] for t in request.tools}
        assert not any(n.startswith(("file_", "workspace_")) for n in names)
        seen.setdefault("tools", names)
        run_id = request.metadata["run_id"]
        i = steps.get(run_id, 0)
        steps[run_id] = i + 1
        user = next(m["content"] for m in reversed(request.messages) if m["role"] == "user")
        if user == "parent" and i == 0 and "session_delegate" in names:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_delegate",
                        arguments={"items": [{"objective": "inspect-child"}]},
                    )
                ]
            )
        if user == "inspect-child":
            if i == 0:
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            name="benchmark_write",
                            arguments={"path": "child.txt", "content": "verified by child"},
                        )
                    ]
                )
            return LLMResponse(content="Child produced durable output.")
        return LLMResponse(content="Finished.")

    result = await execute(
        "parent",
        settings_for(BUDGET, profile, tmp_path / "runtime", "mock-model"),
        workspace,
        tmp_path / "lsr",
        MockProvider(responder=responder),
    )
    assert result["succeeded"]
    assert ("session_delegate" in seen["tools"]) == (profile == "multi_session")
    assert len({r["session_id"] for r in result["runs"]}) == (
        2 if profile == "multi_session" else 1
    )
    if profile == "multi_session":
        assert (workspace / "child.txt").read_text() == "verified by child"
        metrics = summarize(tmp_path / "lsr/lsr-trace.jsonl")
        assert metrics["orchestration"]["delegate_count"] == 1


def test_session_report_uses_assigned_conditions_and_excludes_smoke(tmp_path):
    write_json(tmp_path / "environment_manifest.json", {"linux_tool_sandbox_verified": True})
    write_json(
        tmp_path / "experiment_manifest.json",
        {
            "comparison_axis": "single_session_vs_autonomous_multi_session",
            "schedule": [{"profile": p} for p in SESSION_PROFILES],
        },
    )
    for i, (profile, phase, score) in enumerate(
        [
            ("single_session", "formal", 1),
            ("multi_session", "formal", 0.8),
            ("multi_session", "development_smoke", 0),
        ]
    ):
        row = {
            "trial_id": str(i),
            "protocol_hash": "same" if phase == "formal" else "smoke",
            "profile": profile,
            "phase": phase,
            "task_id": "task",
            "task_family": "test",
            "repetition": 0,
            "evidence_kind": "official_model_trial",
            "official_score": score,
            "full_credit": score == 1,
            "threshold_success": score >= 0.8,
            "end_to_end_latency": 10,
            "total_tokens": 100,
            "api_cost": None,
            "terminal_status": "completed",
            "failure_category": None,
            "sessions_created": 1,
            "max_concurrent_llm_calls": 1,
        }
        write_json(tmp_path / f"trials/{profile}/{i}/attempt/record.json", row)
    result = report(tmp_path)
    assert result["real_trials"] == 2
    usage = read_json(tmp_path / "results/session_usage.json")
    assert usage["multi_session"]["attempts"] == 1
    assert usage["multi_session"]["delegated_attempts"] == 0
    comparisons = read_json(tmp_path / "results/paired_comparisons.json")
    assert len(comparisons) == 1
    assert comparisons[0]["score_difference"]["estimate"] == pytest.approx(-0.2)
    assert "V2" not in (tmp_path / "reports/evaluation_report.md").read_text()
    assert json.dumps(usage)
