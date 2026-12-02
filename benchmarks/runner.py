"""python -m benchmarks.runner --repetitions 3 --output .lsr/benchmark.json"""

import argparse
import asyncio
import csv
import json
import math
import tempfile
import time
from pathlib import Path

from lsr import AgentRuntime, RunStatus, Settings
from lsr.config import StorageConfig
from lsr.providers.mock import MockProvider

from .scenarios import REAL_PROMPTS, SCENARIOS, Scenario


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


async def sample(
    root: Path,
    name: str,
    strategy: str,
    delay: float,
    config_path: str | None = None,
    real: bool = False,
):
    settings = Settings.load(config_path)
    if real:
        settings.llm.provider = "openai"
    settings.storage = StorageConfig(
        database_path=root / "state.sqlite3",
        artifact_path=root / "artifacts",
        workspace_path=root / "workspaces",
    )
    scenario = Scenario(name, strategy, delay)
    provider = None if real else MockProvider(responder=scenario.respond, delay=delay / 5)
    app = AgentRuntime(settings, provider=provider)
    scenario.register(app)
    started = time.perf_counter()
    async with app:
        provider = app.provider
        if name == "intent-routing" and strategy == "parallel":
            existing = await app.create_session(
                "BENCH_EXISTING",
                instructions="For each follow-up, call bench.work with value=2 and return only its numeric answer.",
            )
            # An existing idle task workspace is the labeled routing target.
        permissions = set(app.agent.default_tool_permissions)
        if strategy == "sequential":
            permissions -= {"session:spawn", "session:send", "session:wait"}
        root_session = await app.create_session("BENCH_ROOT", permissions=permissions)
        prompt = REAL_PROMPTS[name] if real else "Run the labeled fixture"
        if real:
            prompt += (
                " Work in this single session, using tools sequentially."
                if strategy == "sequential"
                else " Use independent child sessions when useful; wait for required results. "
                "Pass each child a precise objective. Integrate artifacts when delegated."
            )
            if name == "intent-routing" and strategy == "sequential":
                prompt = "Call bench.work with value=2 and return only the numeric answer."
        run = await app.send(root_session.id, prompt)
        if name == "failure-recovery":
            entered = asyncio.create_task(scenario.tool_entered.wait())
            ended = asyncio.create_task(app.wait([run.id]))
            try:
                async with asyncio.timeout(settings.budget.timeout_seconds):
                    await asyncio.wait([entered, ended], return_when=asyncio.FIRST_COMPLETED)
            except TimeoutError:
                pass
            finally:
                for task in [entered, ended]:
                    task.cancel()
                await asyncio.gather(entered, ended, return_exceptions=True)
            if not scenario.tool_entered.is_set():
                metrics = await collect(app, run.id, scenario, provider, started)
                metrics.update(
                    success=False,
                    recovery_success=False,
                    failure_rate=1.0,
                    error={
                        "code": "recovery_not_exercised",
                        "message": "Run ended or timed out before the recovery boundary",
                    },
                )
                return metrics
        else:
            await app.wait([run.id], timeout=settings.budget.timeout_seconds)
        concurrency = app.coordinator.max_active
        if name != "failure-recovery":
            metrics = await collect(app, run.id, scenario, provider, started)
            metrics["maximum_active_concurrency"] = concurrency
            if name == "intent-routing" and strategy == "parallel":
                calls = await app.store.query(
                    "SELECT arguments FROM tool_calls WHERE name='session_send'"
                )
                arguments = json.loads(calls[0]["arguments"]) if calls else {}
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                metrics["routing_accuracy"] = float(arguments.get("session_id") == existing.id)
            return metrics
    if name == "failure-recovery":
        initial_retries = getattr(provider, "retry_count", 0)
        scenario.recovered = True
        restored = AgentRuntime(settings, provider=None if real else provider)
        scenario.register(restored)
        async with restored:
            await restored.wait([run.id], timeout=settings.budget.timeout_seconds)
            metrics = await collect(restored, run.id, scenario, restored.provider, started)
            if real:
                metrics["retry_count"] += initial_retries
            metrics["maximum_active_concurrency"] = max(
                concurrency, restored.coordinator.max_active
            )
            return metrics


async def collect(app, run_id, scenario, provider, started):
    run = await app.store.run(run_id)
    rows = await app.store.query("SELECT data FROM runs")
    usages = [json.loads(row["data"])["usage"] for row in rows]
    success = run.status == RunStatus.SUCCEEDED and run.result == scenario.expected
    return {
        "scenario": scenario.name,
        "strategy": scenario.strategy,
        "mode": "mock" if isinstance(provider, MockProvider) else "real",
        "success": success,
        "result": run.result,
        "error": run.error,
        "latency_seconds": time.perf_counter() - started,
        "total_llm_calls": sum(u["llm_calls"] for u in usages),
        "input_tokens": sum(u["input_tokens"] for u in usages),
        "output_tokens": sum(u["output_tokens"] for u in usages),
        "total_tokens": sum(u["total_tokens"] for u in usages),
        "tokens_estimated": any(u["estimated"] for u in usages),
        "tool_calls": sum(u["tool_calls"] for u in usages),
        "sessions_created": len(await app.store.query("SELECT id FROM sessions")),
        "maximum_active_concurrency": app.coordinator.max_active,
        "failure_rate": float(not success),
        "retry_count": getattr(provider, "retry_count", 0),
        "recovery_success": success if scenario.name == "failure-recovery" else None,
        "routing_accuracy": None,
    }


async def run(options):
    work = Path(".lsr/benchmarks")
    await asyncio.to_thread(work.mkdir, parents=True, exist_ok=True)
    rows = []
    for name in options.scenarios:
        for strategy in ["sequential", "parallel"]:
            for _ in range(options.repetitions):
                with tempfile.TemporaryDirectory(dir=work) as directory:
                    rows.append(
                        await sample(
                            Path(directory),
                            name,
                            strategy,
                            options.delay,
                            options.config,
                            options.real,
                        )
                    )
    summary = []
    for name in options.scenarios:
        for strategy in ["sequential", "parallel"]:
            samples = [r for r in rows if r["scenario"] == name and r["strategy"] == strategy]
            summary.append(
                {
                    "scenario": name,
                    "strategy": strategy,
                    "task_success_rate": sum(r["success"] for r in samples) / len(samples),
                    "p50_latency_seconds": percentile([r["latency_seconds"] for r in samples], 0.5),
                    "p95_latency_seconds": percentile(
                        [r["latency_seconds"] for r in samples], 0.95
                    ),
                }
            )
    output = Path(options.output)
    await asyncio.to_thread(output.parent.mkdir, parents=True, exist_ok=True)
    await asyncio.to_thread(
        output.write_text,
        json.dumps(
            {
                "mode": "real" if options.real else "mock",
                "delay_seconds": options.delay,
                "repetitions": options.repetitions,
                "summary": summary,
                "samples": rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    with output.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(summary, indent=2))
    if not all(row["success"] for row in rows):
        raise SystemExit("One or more scored benchmark samples failed")


def main():
    parser = argparse.ArgumentParser(description="Deterministic mock runtime benchmarks")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--delay", type=float, default=0.15)
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=SCENARIOS)
    parser.add_argument("--output", default=".lsr/benchmark.json")
    parser.add_argument("--config", help="Provider/runtime TOML configuration")
    parser.add_argument(
        "--real", action="store_true", help="Use a real model; requires an API key and incurs cost"
    )
    options = parser.parse_args()
    if options.repetitions < 1 or options.delay < 0:
        parser.error("repetitions must be positive and delay nonnegative")
    asyncio.run(run(options))


if __name__ == "__main__":
    main()
