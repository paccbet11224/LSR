"""JSON-only, non-interactive CLI. No parsing of interactive terminal output."""

import argparse
import asyncio
import json
import math
from pathlib import Path

from lsr import AgentRuntime, Settings
from lsr.config import StorageConfig
from lsr.errors import LSRError


async def execute(args):
    config = Settings.load(args.config)
    if args.profile is not None:
        config.profile = args.profile
    if not math.isfinite(args.timeout) or args.timeout < 0:
        raise ValueError("timeout must be finite and non-negative")
    if args.output.resolve() == args.trace.resolve():
        raise ValueError("result and trace require different output paths")
    if args.mock:
        config.llm.provider = "mock"
    workspace = args.workspace.resolve()
    config.storage = StorageConfig(
        database_path=workspace / "state.sqlite3",
        workspace_path=workspace / "sessions",
        artifact_path=workspace / "artifacts",
    )
    async with AgentRuntime(config) as app:
        run = await app.task_api.submit(args.task_file.read_text(encoding="utf-8-sig"), args.input)
        await app.task_api.wait(run.id, args.timeout)
        result = await app.task_api.export(run.id, args.output, args.trace)
        if not result["completed"]:
            await app.task_api.cancel(run.id)
            result = await app.task_api.export(run.id, args.output, args.trace)
        print(
            json.dumps(
                {
                    "status": result["status"],
                    "completed": result["completed"],
                    "succeeded": result["succeeded"],
                    "output": str(args.output.resolve()),
                    "trace": str(args.trace.resolve()),
                }
            )
        )
        return 0 if result["succeeded"] else 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Execute one task scope and export machine-readable results"
    )
    parser.add_argument(
        "--profile",
        choices=[
            "single_sequential",
            "single_parallel_tools",
            "multi_sequential",
            "lsr_v1",
            "lsr_v2",
        ],
        default=None,
    )
    parser.add_argument("--task-file", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--input", type=Path, action="append", default=[])
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--config")
    parser.add_argument("--mock", action="store_true")
    try:
        return asyncio.run(execute(parser.parse_args(argv)))
    except (LSRError, ValueError, OSError) as exc:
        print(json.dumps({"status": "ERROR", "error_type": type(exc).__name__}))
        return 1
