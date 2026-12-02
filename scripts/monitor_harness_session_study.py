"""Read-only live progress for the current experiment; no model calls or scheduling."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--status", type=Path, required=True)
    parser.add_argument("--expected", type=int, default=48)
    args = parser.parse_args()
    seen = set()
    args.status.parent.mkdir(parents=True, exist_ok=True)
    while True:
        rows = [json.loads(p.read_text()) for p in args.root.glob("trials/*/*/*/record.json")]
        rows = sorted(
            (r for r in rows if r.get("phase") == "formal"), key=lambda r: r["finished_at"]
        )
        summary = {"formal_attempts": len(rows), "planned": args.expected, "profiles": {}}
        for profile in ("single_session", "multi_session"):
            group = [r for r in rows if r["profile"] == profile]
            known = [r for r in group if r.get("sessions_created") is not None]
            scored = [r for r in group if r.get("official_score") is not None]
            summary["profiles"][profile] = {
                "attempts": len(group),
                "scored": len(scored),
                "mean_score_interim": sum(r["official_score"] for r in scored) / len(scored)
                if scored
                else None,
                "sessions_observed": len(known),
                "delegated": sum(r["sessions_created"] > 1 for r in known),
                "failures": dict(
                    Counter(r["failure_category"] for r in group if r.get("failure_category"))
                ),
            }
        args.status.write_text(json.dumps(summary, indent=2) + "\n")
        for row in rows:
            if row["trial_id"] in seen:
                continue
            seen.add(row["trial_id"])
            fields = (
                "task_id",
                "profile",
                "official_score",
                "end_to_end_latency",
                "total_tokens",
                "sessions_created",
                "max_concurrent_llm_calls",
                "terminal_status",
                "failure_category",
            )
            print(
                json.dumps(
                    {
                        "completed": len(seen),
                        "planned": args.expected,
                        **{k: row.get(k) for k in fields},
                    }
                ),
                flush=True,
            )
        if len(rows) >= args.expected:
            print(json.dumps({"event": "all_formal_attempts_recorded", **summary}), flush=True)
            return
        running = False
        for process in Path("/proc").iterdir():
            if not process.name.isdigit():
                continue
            try:
                command = (process / "cmdline").read_bytes().split(b"\0")
                if any(p.endswith(b"/continue_harness_session_study.py") for p in command):
                    running = True
                    break
            except (PermissionError, FileNotFoundError, ProcessLookupError):
                pass
        if not running:
            print(
                json.dumps({"event": "controller_stopped_before_completion", **summary}), flush=True
            )
            return
        time.sleep(15)


if __name__ == "__main__":
    main()
