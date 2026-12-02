"""Synthetic scheduling check only: no paid calls and no benchmark answers."""

import argparse
import asyncio
import json
from pathlib import Path

from benchmarks.harness_bench.adapter import execute
from benchmarks.harness_bench.common import read_json, write_json
from benchmarks.harness_bench.runner import settings_for
from lsr.models import LLMResponse, ToolCall, Usage
from lsr.providers.mock import MockProvider


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    workspace = args.output / "workspace"
    workspace.mkdir()
    active = peak = 0
    steps = {}

    async def responder(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.25)
            rid = request.metadata["run_id"]
            i = steps.get(rid, 0)
            steps[rid] = i + 1
            instruction = next(
                m["content"] for m in reversed(request.messages) if m["role"] == "user"
            )
            usage = Usage(input_tokens=10, output_tokens=2, total_tokens=12)
            if instruction == "parent" and i == 0:
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            name="session_spawn_batch",
                            arguments={
                                "items": [{"objective": "child-a"}, {"objective": "child-b"}]
                            },
                        )
                    ],
                    usage=usage,
                )
            if instruction.startswith("child-") and i == 0:
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            name="benchmark_write",
                            arguments={
                                "path": instruction + ".txt",
                                "content": "synthetic engineering fixture",
                            },
                        )
                    ],
                    usage=usage,
                )
            return LLMResponse(content="Synthetic work complete.", usage=usage)
        finally:
            active -= 1

    settings = settings_for(
        read_json(args.budget), "multi_session", args.output / "runtime", "synthetic-mock-only"
    )
    result = await execute(
        "parent", settings, workspace, args.output / "lsr", MockProvider(responder=responder)
    )
    sessions = len({r["session_id"] for r in result["runs"]})
    checks = {
        "native_completed": result["completed"] and result["succeeded"],
        "three_executed_sessions": sessions == 3,
        "three_concurrent_provider_calls": peak == 3,
        "two_child_outputs": all(
            (workspace / (name + ".txt")).exists() for name in ("child-a", "child-b")
        ),
    }
    evidence = {
        "kind": "synthetic_native_scheduling_validation_not_model_performance",
        "paid_model_calls": 0,
        "benchmark_task_answers": 0,
        "checks": checks,
        "passed": all(checks.values()),
        "observed_concurrent_provider_calls": peak,
        "sessions_executed": sessions,
        "latency_seconds_synthetic_only": result["end_to_end_latency"],
    }
    write_json(args.output / "validation.json", evidence)
    print(json.dumps(evidence, indent=2))
    return 0 if evidence["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
