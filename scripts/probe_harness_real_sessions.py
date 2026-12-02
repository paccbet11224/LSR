"""One explicit-goal real-model Session API diagnostic, excluded from benchmark scores.

Uses the unchanged official proxy, OCI contract and frozen full-V2 agent image.
Runs between completed smoke and formal work, or after formal completion.
No benchmark task or oracle is used, and no formal trial runs concurrently.
"""

import argparse
import importlib
import json
from pathlib import Path
from uuid import uuid4

from benchmarks.harness_bench.common import digest, read_json, source_identity, write_json
from benchmarks.harness_bench.runner import authorize, settings_for
from benchmarks.harness_bench.trace_export import provider_intervals
from benchmarks.harness_bench.upstream import install, load

PROMPT = """This is a Session API capability diagnostic, not a benchmark task.
Create exactly two native child Sessions and let both execute real work.
Give one child the objective of writing probe-a.txt in the shared task workspace,
using benchmark_write, with content ALPHA. Give the other child the independent
objective of writing probe-b.txt with content BETA using benchmark_write.
Use session_spawn or session_spawn_batch yourself; do not simulate child Sessions
with shell processes or write the children's files in the root Session.
Pass the children the necessary objectives and constraints, then wait for both
to finish and verify the two shared files. Do not create extra Sessions.
Return a brief final status. This explicit Session requirement is part of this
diagnostic only; it is not an instruction change to the autonomous benchmark.
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget", type=Path, required=True)
    parser.add_argument("--formal-output", type=Path, default=Path("evaluation-sessions"))
    parser.add_argument(
        "--checkout",
        type=Path,
        default=Path(".cache/harness-bench/harness-bench-b8d89634c6f445fcc68ceb6744a59bef6cdf4863"),
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    budget = read_json(args.budget)
    model = budget["authorization"]["model"]
    authorize(budget, "openai", model)
    plan = {
        "kind": "real_model_native_session_capability_diagnostic",
        "not_in_main_comparison": True,
        "not_quality_or_speed_evidence": True,
        "benchmark_tasks_used": 0,
        "grader_scores": None,
        "model": model,
        "image": budget["harness_image"],
        "source_hash": source_identity(Path.cwd()),
        "budget_hash": digest(budget),
        "maximum_calls": budget["settings"]["budget"]["max_llm_calls"],
        "token_cap": budget["per_task_tokens"],
        "prompt": PROMPT,
    }
    if args.dry_run:
        write_json(output.with_suffix(".plan.json"), plan)
        print(
            json.dumps(
                {"dry_run": True, "paid_calls": 0, "plan": str(output.with_suffix(".plan.json"))}
            )
        )
        return
    completion = args.formal_output / "continuation_completed.json"
    formal_started = (args.formal_output / "experiment_manifest.json").exists()
    if completion.exists():
        complete = read_json(completion)
        if complete["formal_attempts"] != 48 or complete["planned"] != 48:
            raise SystemExit("Formal study is incomplete; no concurrent diagnostic")
    elif formal_started or not read_json(args.formal_output / "real_smoke_gate.json")["passed"]:
        raise SystemExit("Require completed smoke before formal start, or full formal completion")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "plan.json", plan)
    write_json(output / "budget.authorized.json", budget)
    for name in ("workspace", "runtime", "controller", "trace"):
        (output / name).mkdir()
    upstream = load(args.checkout)
    image_info = json.loads(upstream.docker("image", "inspect", budget["harness_image"]).stdout)[0]
    if image_info["Config"]["Labels"].get("org.lsr.source-sha256") != plan["source_hash"]:
        raise SystemExit("Frozen image/controller source mismatch")
    settings = settings_for(budget, "multi_session", output / "runtime", model)
    install(
        upstream,
        settings,
        image=budget["harness_image"],
        cap_tokens=budget["per_task_tokens"],
        cap_cost=budget["per_task_cost"],
        maximum_rate=max(
            budget["pricing"][k]
            for k in ("input_per_million", "output_per_million", "cached_per_million")
        ),
    )
    spec = importlib.import_module("harness_runtime").SPECS["lsr"]
    token = uuid4().hex[:12]
    state_volume = "hb-state-lsr-realprobe-" + token
    labels = ["--label", "harnessbench.lsr-capability-probe=" + token]
    proxy = upstream.ModelBudgetProxy(
        budget["base_url"],
        max_agent_turns=settings.budget.max_llm_calls,
        temperature=0,
        max_output_tokens=settings.runtime.output_tokens,
        timeout_sec=int(budget["per_task_timeout"]),
        thinking=budget.get("thinking", "off"),
        trace_dir=output / "provider-trace",
        session_id="lsr-realprobe-" + token,
        upstream_api_key=Path(budget["upstream_api_key_file"]).read_text().strip(),
    )
    trial_url = proxy.start()
    process = None
    try:
        config = upstream.render_harness_config(
            spec,
            base_url=trial_url,
            model=model,
            max_tokens=settings.runtime.output_tokens,
            temperature=0,
        )
        (output / "controller/config.json").write_text(config)
        (output / "controller/prompt.txt").write_text(PROMPT)
        (output / "controller/gitconfig").write_text("[safe]\n\tdirectory = /workspace\n")
        upstream.make_readable(output / "controller")
        for name in ("workspace", "runtime", "trace"):
            upstream.make_agent_writable(output / name)
        upstream.docker("volume", "create", *labels, state_volume)
        upstream.stage_contract_state(
            state_volume=state_volume, controller_dir=output / "controller", labels=labels
        )
        process = upstream.run_contract_round(
            spec=spec,
            container_name="hb-lsr-realprobe-" + token,
            image=budget["harness_image"],
            workspace=output / "workspace",
            runtime=output / "runtime",
            state_volume=state_volume,
            controller_dir=output / "controller",
            trace_dir=output / "trace",
            timeout=int(budget["per_task_timeout"]),
            labels=labels,
        )
        (output / "stdout.log").write_text(process.stdout or "")
        (output / "stderr.log").write_text(process.stderr or "")
    finally:
        proxy.close()
        upstream.docker("volume", "rm", "--force", state_volume, check=False)
    provider_summary = proxy.trace_summary or {}
    write_json(output / "provider-summary.json", provider_summary)
    native_file = output / "trace/lsr-result.json"
    native = read_json(native_file) if native_file.exists() else {}
    runs = native.get("runs", [])
    root_session = native.get("session_id")
    run_sessions = {r["id"]: r["session_id"] for r in runs}
    child_sessions = {s for s in run_sessions.values() if s != root_session}
    child_runs = [r for r in runs if r["session_id"] in child_sessions]
    trace_file = output / "trace/lsr-trace.jsonl"
    events = (
        [json.loads(line) for line in trace_file.read_text().splitlines() if line.strip()]
        if trace_file.exists()
        else []
    )
    writers = {
        run_sessions.get(e.get("run_id"))
        for e in events
        if e["type"] == "tool.call.completed"
        and e.get("payload", {}).get("tool_name") in {"benchmark_write", "benchmark.write"}
    }
    markers = {"probe-a.txt": "ALPHA", "probe-b.txt": "BETA"}
    checks = {
        "native_all_runs_succeeded": native.get("completed") and native.get("succeeded"),
        "exactly_three_executed_sessions": len(set(run_sessions.values())) == 3,
        "both_child_sessions_wrote_files": len(child_sessions) == 2 and child_sessions <= writers,
        "marker_files_verified": all(
            (output / "workspace" / name).is_file()
            and (output / "workspace" / name).read_text().strip() == value
            for name, value in markers.items()
        ),
    }
    timing = provider_intervals(
        output / "provider-trace/transactions.jsonl", native.get("end_to_end_latency") or 1
    )
    result = {
        **{
            k: plan[k]
            for k in (
                "kind",
                "not_in_main_comparison",
                "not_quality_or_speed_evidence",
                "benchmark_tasks_used",
                "grader_scores",
                "model",
                "image",
                "source_hash",
            )
        },
        "session_creation_demonstrated": bool(child_sessions),
        "child_model_call_demonstrated": any(
            r.get("usage", {}).get("llm_calls", 0) > 0 for r in child_runs
        ),
        "fixture_passed": all(checks.values()),
        "checks": checks,
        "sessions_executed": len(set(run_sessions.values())),
        "peak_real_http_requests": timing["peak_concurrent_llm_requests"],
        "provider_requests": proxy.model_requests,
        "token_coverage": provider_summary.get("token_coverage"),
        "token_usage": provider_summary.get("token_usage"),
        "actual_api_cost": None,
        "cost_note": "Tariff unverified; planning cap is not an invoice",
        "native_errors": native.get("errors"),
        "container_returncode": process.returncode if process else None,
        "interpretation": "Explicit-goal capability check only. Success does not establish autonomous delegation or benchmark acceleration; service failure is inconclusive.",
    }
    write_json(output / "diagnostic-result.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
