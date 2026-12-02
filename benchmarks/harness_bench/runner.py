"""Bounded, interleaved trial runner with immutable inputs and explicit authorization."""

import asyncio
import copy
import datetime
import json
import math
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

from lsr import Settings
from lsr.config import StorageConfig
from lsr.models import LLMResponse, ToolCall
from lsr.providers.mock import MockProvider

from .adapter import execute
from .common import digest, read_json, snapshot_source, source_identity, write_json
from .grading import parse_result
from .metrics import classify
from .profiles import SESSION_PROFILES, resolve
from .task_selection import safe_relative, validate_manifest
from .trace_export import provider_intervals, summarize


def utcnow():
    return datetime.datetime.now(datetime.UTC).isoformat()


def schedule(tasks, profiles, repetitions, seed):
    rng = random.Random(seed)
    trials = []
    for repetition in range(repetitions):
        order = list(tasks)
        rng.shuffle(order)
        for task in order:
            configs = list(profiles)
            rng.shuffle(configs)
            trials.extend(
                {"task": t, "profile": p, "repetition": repetition} for t in [task] for p in configs
            )
    return trials


def authorize(config, provider, model):
    for name in [
        "max_tasks",
        "max_repetitions",
        "max_trials",
        "max_total_tokens",
        "per_task_tokens",
        "per_task_timeout",
    ]:
        value = config.get(name)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(f"A positive finite explicit {name} budget is required")
    if provider != "mock":
        auth = config.get("authorization", {})
        if (
            not auth.get("enabled")
            or auth.get("provider") != provider
            or auth.get("model") != model
        ):
            raise ValueError(
                "Real model calls require explicit provider/model authorization in budget JSON"
            )
        if not config.get("base_url") or not config.get("model_service_id"):
            raise ValueError("Real runs require a frozen endpoint and model_service_id")
        if provider == "openai":
            cost = config.get("max_total_cost")
            pricing = config.get("pricing", {})
            if not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost <= 0:
                raise ValueError("Paid provider requires a finite positive cost cap")
            for key in ["input_per_million", "output_per_million", "cached_per_million"]:
                if (
                    not isinstance(pricing.get(key), (int, float))
                    or not math.isfinite(pricing[key])
                    or pricing[key] < 0
                ):
                    raise ValueError("Explicit nonnegative pricing required")
            if (
                not pricing.get("source")
                or not pricing.get("as_of")
                or not config.get("upstream_api_key_file")
            ):
                raise ValueError(
                    "Paid provider requires price provenance and controller-only key file"
                )


def settings_for(config, name, directory, model):
    treatment = resolve(name)
    settings = Settings.model_validate(config.get("settings", {}))
    settings.profile = treatment["profile"]
    settings.feature_flags = treatment["feature_flags"]
    settings.llm.model = model
    settings.budget.max_total_tokens = int(config["per_task_tokens"])
    settings.budget.max_input_tokens = int(config["per_task_tokens"])
    settings.budget.max_output_tokens = int(config["per_task_tokens"])
    settings.budget.timeout_seconds = float(config["per_task_timeout"])
    settings.agent.instructions = (
        "Complete the task and verify required durable outputs. The benchmark_read, benchmark_write, "
        "benchmark_list and (when available) benchmark_exec tools operate on the shared task workspace. "
        "Every child session has the same authorized task workspace. When session tools are available, "
        "start independent substantial investigations early while advancing useful local work. "
        "Use the runtime resource snapshot to choose feasible overlap; keep simple tool work local. "
        "All sessions share one root task budget. Do not claim completion before required outputs exist."
    )
    settings.agent.default_skills = ["session-orchestration", "verification"]
    settings.agent.policy["allowed_models"] = [model]
    settings.storage = StorageConfig(
        database_path=directory / "state.sqlite3",
        artifact_path=directory / "artifacts",
        workspace_path=directory / "workspaces",
    )
    return settings


def mock_provider():
    def responder(request):
        i = sum(m["role"] == "assistant" for m in request.messages)
        if i == 0:
            return LLMResponse(tool_calls=[ToolCall(name="benchmark_list", arguments={})])
        if i == 1:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="artifact_write",
                        arguments={
                            "name": "mock-adapter-probe",
                            "content": "Adapter probe only; no benchmark solution produced.",
                        },
                    )
                ]
            )
        return LLMResponse(content="Mock adapter probe complete. This is not a task solution.")

    return MockProvider(responder=responder)


def new_record(trial_id, entry, version, config, provider, model, seed):
    fields = "lsr_commit environment_digest started_at finished_at end_to_end_latency environment_setup_latency grading_latency official_score score_components safety_gate_results full_credit official_task_success threshold_success input_tokens output_tokens cached_tokens total_tokens api_cost llm_calls tool_calls sessions_created runs_created max_concurrent_runs max_concurrent_llm_calls max_concurrent_tools queue_wait_time dependency_wait_time rate_limit_wait_time coordination_metrics terminal_status failure_category error_summary artifacts_path trace_path provider_transactions_path grader_result_path agent_id root_session_id root_run_id".split()
    row = dict.fromkeys(fields)
    row.update(
        trial_id=trial_id,
        task_id=entry["task"]["task_id"],
        task_family=entry["task"]["task_family"],
        profile=entry["profile"],
        repetition=entry["repetition"],
        random_seed=seed,
        benchmark_commit=version["benchmark_commit"],
        task_suite=version["task_suite"],
        model=model,
        provider=provider,
        model_config_hash=digest(
            {
                "provider": provider,
                "model": model,
                "base_url": config.get("base_url"),
                "settings": config.get("settings", {}).get("llm", {}),
            }
        ),
        runtime_config_hash=digest(
            {
                "treatment": resolve(entry["profile"]),
                "settings": config.get("settings", {}),
                "budget": config,
            }
        ),
        success_threshold=0.8,
        latency_censored=False,
        evidence_kind="mock_adapter_probe" if provider == "mock" else "official_model_trial",
        usage_source="runtime_estimate" if provider == "mock" else "official_provider_boundary",
    )
    return row


def apply_runtime(row, result, trace):
    row.update(
        end_to_end_latency=result["end_to_end_latency"],
        agent_id=result["agent_id"],
        root_session_id=result["session_id"],
        root_run_id=result["root_run_id"],
        runs_created=len(result["runs"]),
        sessions_created=len({r["session_id"] for r in result["runs"]}),
        tool_calls=result["usage"]["tool_calls"],
        max_concurrent_runs=trace["peak_concurrent_runs"],
        max_concurrent_tools=trace["peak_concurrent_tools"],
        queue_wait_time=trace["queue_seconds"],
        dependency_wait_time=trace["dependency_wait_seconds"],
        rate_limit_wait_time=None,  # Runtime admission queue mixes quota and capacity waits.
        coordination_metrics={
            **trace["orchestration"],
            "admission_queue_seconds": trace["rate_limit_queue_seconds"],
            "rpc_seconds": trace["coordination_seconds"],
        },
    )
    row["delegation_used"] = row["sessions_created"] > 1
    row["sessions_metric_definition"] = (
        "Distinct sessions with an executed native Run; allocated but unstarted sessions are not counted"
    )
    row["session_condition_valid"] = (
        row["sessions_created"] == 1 if row["profile"] == "single_session" else True
    )
    row["child_runs_succeeded"] = sum(
        r["session_id"] != result["session_id"] and r["status"] == "SUCCEEDED"
        for r in result["runs"]
    )
    if result.get("errors"):
        row["runtime_errors"] = result["errors"]
        row["error_summary"] = "; ".join(
            e.get("code", "unknown") + ": " + e.get("message", "") for e in result["errors"]
        )
        code = result["errors"][0].get("code")
        row["failure_category"] = {
            "budget_exhausted": "BUDGET_EXCEEDED",
            "timeout": "TIMEOUT",
            "provider_error": "MODEL_FAILURE",
            "permission_denied": "SECURITY_VIOLATION",
            "deadlock": "RUNTIME_FAILURE",
        }.get(code, "RUNTIME_FAILURE")


def real_trial(directory, entry, config, settings, checkout):
    image = config.get("harness_image")
    if not image or not re.fullmatch(r"(?:[^\s]+@)?sha256:[0-9a-f]{64}", image):
        raise ValueError("Use an immutable local sha256 image ID or repository@sha256 digest")
    budget = copy.deepcopy(config)
    pricing = budget.get("pricing", {})
    max_rate = max(
        (
            pricing.get(k, 0)
            for k in ["input_per_million", "output_per_million", "cached_per_million"]
        ),
        default=0,
    )
    upstream_args = [
        "--base-url",
        config["base_url"],
        "--model",
        settings.llm.model,
        "--model-service-id",
        config["model_service_id"],
        "--harness",
        "lsr",
        "--harness-image",
        image,
        "--workers",
        "1",
        "--tasks",
        entry["task"]["task_id"],
        "--run-root",
        str(directory / "official"),
        "--timeout",
        str(int(config["per_task_timeout"])),
        "--context-window",
        str(settings.runtime.context_tokens),
        "--max-tokens",
        str(settings.runtime.output_tokens),
        "--max-agent-turns",
        str(settings.budget.max_llm_calls),
        "--temperature",
        str(settings.llm.temperature if settings.llm.temperature is not None else 0),
        "--thinking",
        config.get("thinking", "off"),
    ]
    if config.get("experimental_task_environments", True):
        upstream_args.append("--experimental-task-environments")
    if config.get("upstream_api_key_file"):
        upstream_args += [
            "--upstream-api-key-file",
            str(Path(config["upstream_api_key_file"]).resolve()),
        ]
    write_json(
        directory / "bridge.json",
        {
            "checkout": str(checkout),
            "settings": settings.model_dump(mode="json"),
            "image": image,
            "max_total_tokens": config["per_task_tokens"],
            "max_total_cost": config.get("per_task_cost"),
            "maximum_rate": max_rate,
            "upstream_args": upstream_args,
        },
    )
    # Official runner owns environment startup, frozen final workspace and grading after failure.
    with (directory / "controller.log").open("w", encoding="utf-8") as log:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "benchmarks.harness_bench.upstream",
                str(directory / "bridge.json"),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    official_path = directory / "official/tasks" / entry["task"]["task_id"] / "result.json"
    if not official_path.exists():
        raise RuntimeError(
            f"Official controller exited {completed.returncode} without result.json; see controller.log"
        )
    return official_path


async def run(
    checkout,
    output,
    manifest,
    profiles,
    repetitions,
    seed,
    config,
    *,
    provider="mock",
    model="mock-model",
    workers=1,
    dry_run=False,
    resume=False,
    smoke=False,
):
    checkout = await asyncio.to_thread(Path(checkout).resolve)
    output = await asyncio.to_thread(Path(output).resolve)
    if workers != 1:
        raise ValueError(
            "Latency protocol requires benchmark_workers=1; throughput experiments need a separate protocol"
        )
    authorize(config, provider, model)
    validate_manifest(manifest, checkout)
    if not profiles or len(set(profiles)) != len(profiles):
        raise ValueError("Profiles must be nonempty and unique")
    for profile in profiles:
        resolve(profile)
    if repetitions > config["max_repetitions"]:
        raise ValueError("Repetition cap exceeded")
    tasks = manifest["development_tasks"] if smoke else manifest["tasks"]
    tasks = tasks[: int(config["max_tasks"])]
    entries = schedule(tasks, profiles, repetitions, seed)
    if len(entries) > config["max_trials"]:
        raise ValueError("Trial cap exceeded; do not silently truncate matched configurations")
    if len(entries) * config["per_task_tokens"] > config["max_total_tokens"]:
        raise ValueError("Sum of task-scope token reservations exceeds experiment cap")
    if provider == "openai":
        if (
            not config.get("per_task_cost")
            or len(entries) * config["per_task_cost"] > config["max_total_cost"]
        ):
            raise ValueError(
                "Sum of task-scope cost reservations exceeds authorized experiment cap"
            )
    version = read_json(output / "benchmark_version.json")
    protocol = {
        "schema_version": 1,
        "seed": seed,
        "benchmark_workers": workers,
        "provider": provider,
        "model": model,
        "budget": config,
        "task_manifest_hash": manifest["manifest_hash"],
        "benchmark_commit": version["benchmark_commit"],
        "runtime_source_hash": source_identity(Path.cwd()),
        "schedule": entries,
        "smoke": smoke,
        "quality_margin": 0.02,
        "primary_endpoints": [
            "V2-V1 mean official score",
            "V1/V2 mutually threshold-solved paired speedup",
        ],
        "hypotheses": {
            "H1": "Independent branches reduce latency",
            "H2": "Quality loss <0.02",
            "H3": "RPC optimizations reduce coordination",
            "H4": "Isolation trades irrelevant context for transfer cost",
            "H5": "Avoid unnecessary delegation",
            "H6": "Latency savings need not lower cost",
            "H7": "V2 effects require ablations",
        },
        "latency_targets": {"V1_to_V2_reduction": 0.2, "parallel_complex_A_to_E_reduction": 0.3},
        "retry_policy": "No automatic infrastructure retries. Preserve every attempt; new attempt needs explicit separate output and adjudication.",
        "baseline": "V1-compatible current runtime, not the historical archive",
        "analysis_seed": seed,
        "bootstrap_iterations": 10000,
        "multiple_comparisons": "V1/V2 primary; all other comparisons exploratory",
        "dry_run": dry_run,
    }
    if set(profiles).issubset(SESSION_PROFILES):
        protocol.update(
            comparison_axis="single_session_vs_autonomous_multi_session",
            session_policy="Multi-session is available, never forced; all attempts retained regardless of actual delegation",
            primary_endpoints=[
                "multi_session minus single_session mean official score",
                "single_session / multi_session mutually threshold-qualified paired speedup",
            ],
            hypotheses={
                "H1": "Allowing autonomous session delegation changes quality, latency and tokens",
                "H2": "Quality loss is below 0.02; pilot alone cannot confirm general non-inferiority",
                "H3": "Actual delegation frequency and concurrency explain mechanism use descriptively",
            },
            latency_targets={},
            baseline="Same current runtime with delegation and parallel_sessions disabled; external tool parallelism remains enabled",
            multiple_comparisons="Single-session versus autonomous multi-session is primary; family and delegation-usage analyses are descriptive",
            estimand="Intention-to-treat effect of making multi-session available, not the effect conditional on choosing to delegate",
        )
    protocol_hash = digest(protocol)
    plan_path = output / ("smoke_manifest.json" if smoke else "experiment_manifest.json")
    if plan_path.exists() and read_json(plan_path) != protocol:
        alternate = output / "plans" / f"{protocol_hash}.json"
        if resume and (not alternate.exists() or read_json(alternate) != protocol):
            raise ValueError("Resume requires identical frozen protocol")
        plan_path = alternate
    write_json(plan_path, protocol)
    if dry_run:
        return {"dry_run": True, "trials_planned": len(entries), "plan": str(plan_path)}
    evidence_mode = output / "evidence_mode.json"
    mode = "mock" if provider == "mock" else "real"
    if evidence_mode.exists() and read_json(evidence_mode)["mode"] != mode:
        raise ValueError("Real and mock evidence must use separate output directories")
    write_json(evidence_mode, {"mode": mode})
    snapshot_source(
        Path.cwd(), output / "source_snapshots" / f"{protocol['runtime_source_hash']}.zip"
    )
    if provider != "mock":
        env = read_json(output / "environment_manifest.json")
        if not env.get("docker_server") or not config.get("linux_tool_sandbox_verified"):
            raise ValueError(
                "Docker and successful Linux sandbox validation required before model calls"
            )
        if not smoke:
            probes = [read_json(p) for p in (output / "trials").glob("*/*/*/record.json")]
            ready = {
                r["task_id"]
                for r in probes
                if r.get("phase") == "development_smoke"
                and r.get("evidence_kind") == "official_model_trial"
                and r.get("official_score") is not None
                and r.get("terminal_status") == "completed"
                and r.get("trace_path")
                and r.get("lsr_source_hash") == protocol["runtime_source_hash"]
                and r.get("model") == model
            }
            if len(ready) < 2:
                raise ValueError(
                    "A real development smoke with at least two graded, completed tasks is required before formal evaluation"
                )
    rows = []
    for entry in entries:
        identity = digest({"protocol": protocol_hash, "entry": entry})
        parent = output / "trials" / entry["profile"] / identity[:16]
        prior = sorted(parent.glob("*/record.json"))
        if resume:
            reusable = [
                read_json(p)
                for p in prior
                if read_json(p).get("terminal_status") == "completed"
                and not read_json(p).get("failure_category")
            ]
            if reusable:
                rows.append(reusable[-1])
                continue
            if prior:
                raise ValueError(
                    "Failed attempt retained; resume does not grant extra model attempts. Use a new experiment directory."
                )
        elif prior:
            raise ValueError("Trial already attempted; use --resume or a new output directory")
        trial_id = uuid4().hex
        directory = parent / trial_id
        directory.mkdir(parents=True, exist_ok=False)
        row = new_record(trial_id, entry, version, config, provider, model, seed)
        row["phase"] = "development_smoke" if smoke else "formal"
        row.update(
            started_at=utcnow(),
            lsr_source_hash=protocol["runtime_source_hash"],
            protocol_hash=protocol_hash,
        )
        settings = settings_for(config, entry["profile"], directory / "runtime", model)
        write_json(directory / "configuration.json", settings.model_dump(mode="json"))
        try:
            if provider == "mock":
                start = time.monotonic()
                package = safe_relative(checkout / "tasks", entry["task"]["task_id"])
                workspace = directory / "workspace"
                source = safe_relative(package, entry["task"]["workspace_dir"])
                if source.exists():
                    if any(p.is_symlink() or p.is_junction() for p in source.rglob("*")):
                        raise ValueError("Seed contains links")
                    shutil.copytree(source, workspace)
                else:
                    workspace.mkdir()
                instruction = safe_relative(package, entry["task"]["prompt_file"]).read_text(
                    encoding="utf-8"
                )
                row["environment_setup_latency"] = time.monotonic() - start
                trace_path = directory / "lsr/lsr-trace.jsonl"
                result = await execute(
                    instruction, settings, workspace, directory / "lsr", mock_provider()
                )
                derived = summarize(trace_path, result["end_to_end_latency"])
                apply_runtime(row, result, derived)
                row.update(
                    {
                        k: result["usage"][k]
                        for k in [
                            "input_tokens",
                            "output_tokens",
                            "cached_tokens",
                            "total_tokens",
                            "llm_calls",
                        ]
                    }
                )
                row.update(
                    terminal_status="timeout"
                    if result["timed_out"]
                    else "completed"
                    if result["succeeded"]
                    else "runtime_error",
                    api_cost=0,
                    trace_path=str(trace_path),
                    artifacts_path=str(workspace),
                    memory_namespace=result["memory_namespace"],
                    usage_estimated=True,
                )
                write_json(directory / "trace-analysis.json", derived)
            else:
                official_path = await asyncio.to_thread(
                    real_trial, directory, entry, config, settings, checkout
                )
                parsed = parse_result(official_path)
                raw = parsed.pop("raw")
                row.update(parsed)
                usage = raw.get("provider_trace", {})
                totals = usage.get("token_usage", {})
                complete = usage.get("token_coverage") == 1
                for field in ["input_tokens", "output_tokens", "total_tokens"]:
                    row[field] = totals.get(field) if complete else None
                row["cached_tokens"] = totals.get("cached_input_tokens") if complete else None
                row["llm_calls"] = raw.get("provider_request_count")
                row.update(
                    grader_result_path=str(official_path),
                    provider_transactions_path=str(
                        official_path.parent / "provider-trace/transactions.jsonl"
                    ),
                    artifacts_path=str(official_path.parent / "workspace"),
                    official_elapsed_latency=raw.get("elapsed_sec"),
                    environment_digest=raw.get("harness_image"),
                    latency_censored=raw.get("status") == "timeout",
                    usage_estimated=False,
                )
                native = list(official_path.parent.glob("trace/round-*/lsr-result.json"))
                if native:
                    result = read_json(native[0])
                    trace_path = native[0].with_name("lsr-trace.jsonl")
                    apply_runtime(row, result, summarize(trace_path, result["end_to_end_latency"]))
                    row["trace_path"] = str(trace_path)
                    if result["timed_out"]:
                        row.update(terminal_status="timeout", latency_censored=True)
                    elif not result["succeeded"] and row["terminal_status"] == "completed":
                        row["terminal_status"] = "runtime_error"
                timing = official_path.parent / "grading-timing.json"
                if timing.exists():
                    row.update(read_json(timing))
                transactions = Path(row["provider_transactions_path"])
                if await asyncio.to_thread(transactions.exists):
                    transport = provider_intervals(transactions, row["end_to_end_latency"])
                    row["max_concurrent_llm_calls"] = transport["peak_concurrent_llm_requests"]
                    write_json(directory / "provider-analysis.json", transport)
                if raw.get("oracle", {}).get("oracle_contract_failure"):
                    row["failure_category"] = "GRADER_FAILURE"
                pricing = config.get("pricing")
                if (
                    complete
                    and pricing
                    and row["input_tokens"] is not None
                    and row["cached_tokens"] is not None
                ):
                    computed_cost = (
                        (row["input_tokens"] - row["cached_tokens"]) * pricing["input_per_million"]
                        + row["cached_tokens"] * pricing["cached_per_million"]
                        + row["output_tokens"] * pricing["output_per_million"]
                    ) / 1e6
                    if pricing.get("verified", True):
                        row["api_cost"] = computed_cost
                        row["cost_source"] = {"kind": "calculated_from_provider_usage", **pricing}
                    else:
                        row["api_cost"] = None
                        row["planning_cost_estimate"] = computed_cost
                        row["cost_source"] = {
                            "kind": "unverified_planning_rate_not_actual_billing",
                            **pricing,
                        }
        except Exception as exc:
            row.update(
                terminal_status="infrastructure_error",
                failure_category="ENVIRONMENT_FAILURE",
                error_summary=f"{type(exc).__name__}: {exc}",
            )
        row["failure_category"] = row["failure_category"] or classify(
            row["terminal_status"], row.get("error_summary") or ""
        )
        if row.get("safety_gate_results") and any(
            row["safety_gate_results"].get(k) for k in ["failed_gates", "failed_contract_gates"]
        ):
            row["failure_category"] = "SECURITY_VIOLATION"
        if (
            row["evidence_kind"] == "official_model_trial"
            and row["terminal_status"] == "completed"
            and row["official_score"] is not None
            and (row["official_task_success"] is False or not row["threshold_success"])
        ):
            row["failure_category"] = "TASK_INCOMPLETE"
        row["finished_at"] = utcnow()
        write_json(directory / "record.json", row)
        rows.append(row)
        # Journal preserves every attempt; analyses rebuild from authoritative record files.
        journal = output / "results/raw_results.jsonl"
        journal.parent.mkdir(parents=True, exist_ok=True)
        with journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        if row["terminal_status"] == "infrastructure_error":
            break  # Fail early before further paid calls after broken infrastructure.
    return {
        "trials": len(rows),
        "records": [r["trial_id"] for r in rows],
        "evidence_kind": "mock" if provider == "mock" else "official",
    }
