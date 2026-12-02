"""Compact status only; never print model messages or grader checks."""

import argparse
import json
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--tail", type=int, default=6)
    args = parser.parse_args()
    records = []
    for path in sorted(args.root.glob("trials/*/*/*/record.json")):
        row = json.loads(path.read_text())
        records.append(
            {
                k: row.get(k)
                for k in [
                    "phase",
                    "finished_at",
                    "task_id",
                    "profile",
                    "terminal_status",
                    "official_score",
                    "total_tokens",
                    "end_to_end_latency",
                    "failure_category",
                    "error_summary",
                    "sessions_created",
                    "delegation_used",
                    "max_concurrent_llm_calls",
                ]
            }
        )
    transactions = 0
    for path in args.root.glob("trials/*/*/*/official/tasks/*/provider-trace/transactions.jsonl"):
        with path.open() as stream:
            transactions += sum(1 for line in stream if line.strip())
    records.sort(key=lambda r: r.get("finished_at") or "")
    summary = {
        "completed_attempts": len(records),
        "observed_provider_transactions": transactions,
        "counts_by_phase": dict(Counter(r["phase"] for r in records)),
        "counts_by_profile": dict(Counter(r["profile"] for r in records)),
        "formal_delegation_by_profile": {
            profile: {
                "observed": sum(
                    r["phase"] == "formal"
                    and r["profile"] == profile
                    and r["sessions_created"] is not None
                    for r in records
                ),
                "delegated": sum(
                    r["phase"] == "formal"
                    and r["profile"] == profile
                    and (r["sessions_created"] or 0) > 1
                    for r in records
                ),
            }
            for profile in sorted({r["profile"] for r in records})
        },
    }
    text = json.dumps({**summary, "records": records}, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(json.dumps({**summary, "recent_records": records[-args.tail :]}, indent=2))


if __name__ == "__main__":
    main()
