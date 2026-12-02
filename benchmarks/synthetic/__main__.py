"""Run A-G: python -m benchmarks.synthetic --output reports/v2-synthetic.json."""

import argparse
import asyncio
import json
import statistics
import tempfile
import time
from pathlib import Path

from lsr import AgentRuntime, Settings
from lsr.config import StorageConfig
from lsr.models import LLMResponse, ToolCall
from lsr.providers.mock import MockProvider
from lsr.rpc import schemas as s
from lsr.tools.registry import SideEffect, ToolDefinition
from lsr.tracing import analyze


def records(request):
    last = max(i for i, m in enumerate(request.messages) if m["role"] == "user")
    return [
        json.loads(m["content"])["data"] for m in request.messages[last:] if m["role"] == "tool"
    ]


def invoke(name, **arguments):
    return LLMResponse(tool_calls=[ToolCall(name=name, arguments=arguments)])


async def sample(root, scenario, variant):
    config = Settings(profile="lsr_v2")
    config.storage = StorageConfig(
        database_path=root / "state.sqlite3",
        workspace_path=root / "workspaces",
        artifact_path=root / "artifacts",
    )
    config.runtime.max_concurrent_runs = 4
    config.runtime.max_concurrent_llm_calls = 4
    config.budget.timeout_seconds = 20
    if variant == "sequential":
        config.profile = "single_sequential"
    if scenario == "G":
        config.llm.requests_per_minute = None if variant == "tpm_only" else 2
        config.llm.tokens_per_minute = 11000 if variant == "tpm_only" else 20000
        config.llm.rate_window_seconds = 0.08
    starts, ends, tool_active, tool_peak, counter = {}, {}, 0, 0, 0
    all_independent_entered = asyncio.Event()

    async def respond(request):
        objective = request.metadata["objective"]
        starts.setdefault(objective, time.monotonic())
        if scenario == "A" and variant == "parallel":
            if len(starts) == 4:
                all_independent_entered.set()
            await all_independent_entered.wait()
        data = records(request)
        await asyncio.sleep(0.015)
        if scenario in {"A", "G"}:
            await asyncio.sleep(0.04)
        elif objective == "root" and scenario in {"B", "C"}:
            if scenario == "B" and not data:
                return invoke(
                    "session_spawn_batch",
                    items=[
                        {"client_ref": "a", "objective": "fast"},
                        {"client_ref": "b", "objective": "dependent", "depends_on": ["a"]},
                        {"client_ref": "c", "objective": "slow"},
                    ],
                )
            if scenario == "C":
                if variant == "batch" and not data:
                    return invoke(
                        "session_spawn_batch",
                        items=[{"client_ref": str(i), "objective": f"child{i}"} for i in range(3)],
                    )
                if variant == "individual" and len(data) < 3:
                    return invoke("session_spawn", objective=f"child{len(data)}")
            spawned = [r for r in data if "run_id" in r and "completed_runs" not in r]
            if data and "items" in data[0]:
                spawned = data[0]["items"]
            if not any("completed_runs" in r for r in data):
                ids = [
                    r["run_id"] for r in spawned if scenario != "B" or r.get("client_ref") == "b"
                ]
                return invoke("session_wait", run_ids=ids)
        elif scenario == "B":
            await asyncio.sleep(0.15 if objective == "slow" else 0.025)
        elif scenario == "D":
            level = int(objective[-1])
            if level < 2 and not data:
                return invoke("session_spawn", objective=f"level{level + 1}")
            if level < 2 and len(data) == 1:
                return invoke("session_wait", run_ids=[data[0]["run_id"]])
        elif scenario in {"E", "F"} and not data:
            return LLMResponse(
                tool_calls=[ToolCall(name="bench_io", arguments={"path": str(i)}) for i in range(4)]
            )
        ends[objective] = time.monotonic()
        return LLMResponse(content="ok")

    async def tool(ctx, args):
        nonlocal tool_active, tool_peak, counter
        tool_active += 1
        tool_peak = max(tool_peak, tool_active)
        before = counter
        await asyncio.sleep(0.035)
        counter = before + 1
        tool_active -= 1
        return {"count": counter, "call_label": args.path}

    app = AgentRuntime(config, provider=MockProvider(responder=respond))
    app.registry.register(
        ToolDefinition(
            "bench.io",
            "deterministic fixture",
            s.FilePath,
            tool,
            frozenset(),
            SideEffect.IDEMPOTENT_WRITE if scenario == "F" else SideEffect.READ_ONLY,
            True,
            resource_access={"counter": "write"} if scenario == "F" else {},
        )
    )
    started = time.monotonic()
    async with app:
        sessions = (
            [await app.create_session(f"job{i}") for i in range(4)]
            if scenario in {"A", "G"}
            else [await app.create_session("level0" if scenario == "D" else "root")]
        )
        roots = [await app.send(session.id, "execute fixture") for session in sessions]
        outcomes = [await app.task_api.wait(run.id, timeout=15) for run in roots]
        elapsed = time.monotonic() - started
        events, cursor = [], 0
        while batch := await app.events.read(cursor):
            events.extend(batch)
            cursor = batch[-1]["sequence"]
        analysis = analyze(events, app.coordinator.limit, config.runtime.max_concurrent_tool_calls)
        success = all(result["succeeded"] for result in outcomes)
        checks = {"all_scopes_succeeded": success}
        if scenario == "A":
            checks["expected_overlap"] = app.provider.max_active == (
                1 if variant == "sequential" else 4
            )
        if scenario == "B":
            checks["no_global_barrier"] = starts.get("dependent", float("inf")) < ends.get(
                "slow", 0
            )
        if scenario == "D":
            checks["nested_progress"] = len(ends) == 3
        if scenario == "E":
            checks["expected_tool_overlap"] = tool_peak == (1 if variant == "sequential" else 4)
            final_request = app.provider.requests[-1]
            checks["stable_result_correlation"] = [
                r["call_label"] for r in records(final_request)
            ] == [str(i) for i in range(4)]
        if scenario == "F":
            checks["correct_final_counter"] = counter == 4 and tool_peak == 1
        if scenario == "G":
            stamps = sorted(starts.values())
            if config.llm.requests_per_minute:
                checks["shared_rpm"] = all(
                    sum(start <= stamp < start + 0.075 for stamp in stamps)
                    <= config.llm.requests_per_minute
                    for start in stamps
                )
            quota = await app.store.query("SELECT * FROM provider_requests ORDER BY admitted_at")
            checks["shared_tpm"] = all(
                sum(
                    r["actual_tokens"] if r["actual_tokens"] is not None else r["reserved_tokens"]
                    for r in quota
                    if start["admitted_at"]
                    <= r["admitted_at"]
                    < start["admitted_at"] + config.llm.rate_window_seconds - 0.001
                )
                <= config.llm.tokens_per_minute
                for start in quota
            )
        output = {
            "scenario": scenario,
            "variant": variant,
            "profile": config.profile,
            "wall_seconds": elapsed,
            "peak_runs": app.coordinator.max_active,
            "peak_llm": app.provider.max_active,
            "peak_tool_handlers": tool_peak,
            "parent_llm_round_trips": sum(
                r.metadata["objective"] == "root" for r in app.provider.requests
            ),
            "checks": checks,
            "analysis": analysis,
        }
        (root / "trace.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in events), encoding="utf-8"
        )
        return output


async def run(args):
    args.output.parent.mkdir(parents=True, exist_ok=True)
    samples = []
    fixtures = [
        ("A", "sequential"),
        ("A", "parallel"),
        ("B", "dependencies"),
        ("C", "individual"),
        ("C", "batch"),
        ("D", "nested"),
        ("E", "sequential"),
        ("E", "parallel"),
        ("F", "contended"),
        ("G", "limited"),
        ("G", "tpm_only"),
    ]
    root = args.output.parent / "synthetic-runs"
    root.mkdir(parents=True, exist_ok=True)
    for repeat in range(args.repetitions):
        for scenario, variant in fixtures:
            directory = Path(tempfile.mkdtemp(prefix=f"{scenario}-{variant}-{repeat}-", dir=root))
            result = await sample(directory, scenario, variant)
            result["trace"] = str(directory / "trace.jsonl")
            samples.append(result)
            print(
                json.dumps(
                    {k: result[k] for k in ["scenario", "variant", "wall_seconds", "checks"]}
                ),
                flush=True,
            )
    comparisons = {}
    for scenario in ["A", "E"]:
        medians = {
            variant: statistics.median(
                r["wall_seconds"]
                for r in samples
                if r["scenario"] == scenario and r["variant"] == variant
            )
            for variant in ["sequential", "parallel"]
        }
        comparisons[scenario] = {
            **medians,
            "reduced_elapsed": medians["parallel"] < medians["sequential"],
        }
    payload = {
        "kind": "deterministic_mock_engineering_validation",
        "repetitions": args.repetitions,
        "samples": samples,
        "comparisons": comparisons,
        "all_checks_passed": all(all(r["checks"].values()) for r in samples)
        and all(r["reduced_elapsed"] for r in comparisons.values()),
        "limitations": "Synthetic mocked decisions and delays only; no evidence of real-model accuracy or real-world speedup. G uses an 80ms quota window for bounded engineering validation.",
    }
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return 0 if payload["all_checks_passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("reports/v2-synthetic.json"))
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("repetitions must be positive")
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
