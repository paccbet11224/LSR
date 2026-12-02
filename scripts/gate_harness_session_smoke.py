"""Fail closed before formal V2/single-session trials unless both smoke conditions ran."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    rows = [json.loads(p.read_text()) for p in args.root.glob("trials/*/*/*/record.json")]
    rows = [r for r in rows if r.get("phase") == "development_smoke"]
    conditions = {"single_session", "multi_session"}
    tasks = {r["task_id"] for r in rows}
    checks = {
        "four_attempts": len(rows) == 4,
        "two_tasks_both_conditions": len(tasks) == 2
        and all(
            {r["profile"] for r in rows if r["task_id"] == task} == conditions for task in tasks
        ),
        "official_completed_scored_traced": all(
            r["evidence_kind"] == "official_model_trial"
            and r["terminal_status"] == "completed"
            and r["official_score"] is not None
            and r.get("trace_path")
            and r.get("provider_transactions_path")
            for r in rows
        ),
        "no_infrastructure_or_runtime_failure": all(
            r.get("failure_category") in {None, "TASK_INCOMPLETE"} for r in rows
        ),
        "same_runtime_and_model": all(
            len({r.get(k) for r in rows}) == 1
            for k in (
                "lsr_source_hash",
                "environment_digest",
                "model",
                "provider",
                "model_config_hash",
            )
        ),
        "actual_single_session_enforced": all(
            r.get("sessions_created") == 1 for r in rows if r["profile"] == "single_session"
        ),
        "multi_session_not_forced": all(
            (r.get("sessions_created") or 0) >= 1 for r in rows if r["profile"] == "multi_session"
        ),
    }
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "development_attempts": len(rows),
        "comparison": "full V2 versus traditional single session; autonomous delegation",
    }
    (args.root / "real_smoke_gate.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
