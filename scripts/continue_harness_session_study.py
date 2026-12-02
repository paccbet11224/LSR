"""Continue untouched cells of a frozen study, retaining every prior failed attempt.

The original controller stops on infrastructure errors and refuses failed resume.
This explicit controller amendment changes only resume adjudication, in memory.
Agent image, native runtime, prompt, schedule, score and existing records stay frozen.
"""

import argparse
import asyncio
import hashlib
import inspect
import json
import re
import shutil
from pathlib import Path

from benchmarks.harness_bench import runner
from benchmarks.harness_bench.common import digest, read_json, source_identity, write_json


def records(root):
    rows = [read_json(p) for p in root.glob("trials/*/*/*/record.json")]
    return [r for r in rows if r.get("phase") == "formal"]


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget", type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    protocol = read_json(root / "experiment_manifest.json")
    budget = read_json(args.budget)
    if protocol["budget"] != budget or protocol["runtime_source_hash"] != source_identity(
        Path.cwd()
    ):
        raise SystemExit("Frozen budget or source differs; no continuation authorized")
    if protocol.get("comparison_axis") != "single_session_vs_autonomous_multi_session":
        raise SystemExit("Only the authorized session comparison is supported")
    manifest = read_json(root / "task_manifest.json")
    profiles = sorted({e["profile"] for e in protocol["schedule"]})
    # Sorting would change randomized profile order, so recover the original input
    # order by matching the already frozen schedule exactly.
    for candidate in (["single_session", "multi_session"], ["multi_session", "single_session"]):
        if (
            runner.schedule(
                manifest["tasks"][: int(budget["max_tasks"])], candidate, 1, protocol["seed"]
            )
            == protocol["schedule"]
        ):
            profiles = candidate
            break
    else:
        raise SystemExit("Cannot reproduce exact frozen schedule")
    original = inspect.getsource(runner.run)
    old = """            if prior:
                raise ValueError(
                    "Failed attempt retained; resume does not grant extra model attempts. Use a new experiment directory."
                )"""
    new = """            if prior:
                if len(prior) != 1:
                    raise ValueError("Ambiguous attempts; explicit adjudication required")
                rows.append(read_json(prior[0]))
                continue"""
    if original.count(old) != 1:
        raise SystemExit("Original controller differs from audited resume block")
    effective = original.replace(old, new)
    amendment = root / "controller_amendments/continue-retained-failures-001"
    amendment.mkdir(parents=True, exist_ok=False)
    (amendment / "original_run.py").write_text(original)
    (amendment / "effective_run.py").write_text(effective)
    shutil.copy2(__file__, amendment / "continuation_script.py")
    write_json(
        amendment / "amendment.json",
        {
            "reason": "Complete untouched scheduled cells while retaining every prior attempt, including failed and partial-score attempts",
            "protocol_hash": digest(protocol),
            "original_function_sha256": hashlib.sha256(original.encode()).hexdigest(),
            "effective_function_sha256": hashlib.sha256(effective.encode()).hexdigest(),
            "changes": "Resume retains and skips every already attempted cell, including failed or partial-score attempts; never retries or overwrites them",
            "unchanged": [
                "frozen source files",
                "agent image",
                "native runtime",
                "model",
                "prompts",
                "tools",
                "budgets",
                "task inputs",
                "schedule",
                "timing",
                "official grading",
                "existing records",
            ],
            "initial_retained_attempts": [r["trial_id"] for r in records(root)],
        },
    )
    namespace = vars(runner).copy()
    exec(compile(effective, str(amendment / "effective_run.py"), "exec"), namespace)
    run = namespace["run"]
    expected = len(protocol["schedule"])
    previous = len(records(root))
    result = None
    while previous < expected:
        # Guard against ambiguous duplicate cells before issuing another model call.
        rows = records(root)
        cells = [(r["task_id"], r["profile"], r["repetition"]) for r in rows]
        if len(cells) != len(set(cells)):
            raise SystemExit("Duplicate cell found; no further calls")
        result = await run(
            Path(read_json(root / "benchmark_version.json")["checkout"]),
            root,
            manifest,
            profiles,
            1,
            protocol["seed"],
            budget,
            provider=protocol["provider"],
            model=protocol["model"],
            resume=True,
        )
        current = records(root)
        print(
            json.dumps(
                {
                    "formal_attempts": len(current),
                    "planned": expected,
                    "no_prior_attempt_retried": True,
                }
            ),
            flush=True,
        )
        if len(current) <= previous:
            raise SystemExit("No forward progress; no further calls")
        previous = len(current)
        if previous == expected:
            break
        latest = max(current, key=lambda r: r["finished_at"])
        if latest["terminal_status"] == "infrastructure_error":
            if latest.get("failure_category") != "MODEL_FAILURE" or not re.search(
                r"HTTP (502|503|504|429)", latest.get("error_summary", "")
            ):
                raise SystemExit("Non-transient infrastructure failure retained; stopping")
            await asyncio.sleep(60)
    write_json(
        root / "continuation_completed.json",
        {
            "formal_attempts": previous,
            "planned": expected,
            "all_attempts_retained": True,
            "retained_failed_cells_not_retried": True,
        },
    )
    print(
        json.dumps(
            {
                "completed": previous == expected,
                "formal_attempts": previous,
                "last_controller_result": result if previous else None,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    asyncio.run(main())
