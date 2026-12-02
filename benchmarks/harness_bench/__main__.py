"""Noninteractive CLI. No implicit paid model calls."""

import argparse
import asyncio
import json
from pathlib import Path

from . import PINNED_COMMIT
from .common import read_json
from .prepare import prepare, validate
from .report import analyze, report
from .runner import run
from .task_selection import freeze, select


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["prepare", "validate", "select", "smoke", "run", "analyze", "report"]
    )
    parser.add_argument(
        "--checkout", type=Path, default=Path(f".cache/harness-bench/harness-bench-{PINNED_COMMIT}")
    )
    parser.add_argument("--commit", default=PINNED_COMMIT)
    parser.add_argument("--output", type=Path, default=Path("evaluation"))
    parser.add_argument("--tasks", type=int, default=24)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--profiles", "--profile", default="single_session,multi_session")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--budget", type=Path, default=Path("benchmarks/harness_bench/budget.mock.json")
    )
    parser.add_argument("--provider", choices=["mock", "local", "openai"], default="mock")
    parser.add_argument("--model", default="mock-model")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    try:
        if args.tasks <= 0 or args.repetitions <= 0:
            raise ValueError("Task and repetition counts must be positive")
        if args.command == "prepare":
            result = prepare(args.checkout, args.output, args.commit)
            result = {
                "prepared": True,
                "commit": result["benchmark"]["benchmark_commit"],
                "docker": result["environment"]["docker_server"],
            }
        elif args.command == "validate":
            result = validate(args.checkout, args.output)
        elif args.command == "select":
            manifest = select(args.checkout, args.tasks, args.seed)
            freeze(args.manifest or args.output / "task_manifest.json", manifest)
            result = {
                "selected": len(manifest["tasks"]),
                "development": len(manifest["development_tasks"]),
                "excluded": len(manifest["excluded"]),
                "hash": manifest["manifest_hash"],
            }
        elif args.command in {"run", "smoke"}:
            result = asyncio.run(
                run(
                    args.checkout,
                    args.output,
                    read_json(args.manifest or args.output / "task_manifest.json"),
                    args.profiles.split(","),
                    args.repetitions,
                    args.seed,
                    read_json(args.budget),
                    provider=args.provider,
                    model=args.model,
                    workers=args.workers,
                    dry_run=args.dry_run,
                    resume=args.resume,
                    smoke=args.command == "smoke",
                )
            )
        elif args.command == "analyze":
            rows, aggregated, _ = analyze(args.output)
            result = {"records": len(rows), "aggregate": aggregated}
        else:
            result = report(args.output)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, FileNotFoundError) as exc:
        parser.exit(2, f"Evaluation refused: {exc}\n")


if __name__ == "__main__":
    main()
