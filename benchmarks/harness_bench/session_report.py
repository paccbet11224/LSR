"""Report the authorized session-availability experiment without version comparisons."""

from .common import read_json, write_json


def write_report(output, rows, summaries, comparison):
    formal = [
        r
        for r in rows
        if r.get("phase") == "formal" and r["evidence_kind"] == "official_model_trial"
    ]
    development = [r for r in rows if r.get("phase") == "development_smoke"]
    usage = {}
    for profile in ("single_session", "multi_session"):
        group = [r for r in formal if r["profile"] == profile]
        known = [r for r in group if r.get("sessions_created") is not None]
        usage[profile] = {
            "attempts": len(group),
            "session_count_observed_attempts": len(known),
            "delegated_attempts": sum(r["sessions_created"] > 1 for r in known),
            "delegation_rate": sum(r["sessions_created"] > 1 for r in known) / len(known)
            if known
            else None,
            "mean_executed_sessions": sum(r["sessions_created"] for r in known) / len(known)
            if known
            else None,
            "peak_provider_concurrency": max(
                (r.get("max_concurrent_llm_calls") or 0 for r in group), default=None
            ),
            "single_condition_violations": sum(r["sessions_created"] != 1 for r in known)
            if profile == "single_session"
            else None,
        }
    write_json(output / "results/session_usage.json", usage)
    protocol_path = output / "experiment_manifest.json"
    protocol = read_json(protocol_path) if protocol_path.exists() else {}
    planned = len(protocol.get("schedule", []))
    table = [
        "| Condition | Attempts | Mean score | Score≥0.8 rate | Mean latency (s) | Total tokens | Delegated / observed |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]

    def fmt(value):
        return (
            "unknown"
            if value is None
            else f"{value:.6g}"
            if isinstance(value, float)
            else str(value)
        )

    for profile in ("single_session", "multi_session"):
        stats = summaries.get(profile, {})
        u = usage[profile]
        values = [
            profile,
            u["attempts"],
            stats.get("mean_official_score"),
            stats.get("threshold_success_rate"),
            stats.get("mean_latency"),
            stats.get("total_tokens"),
            f"{u['delegated_attempts']} / {u['session_count_observed_attempts']}",
        ]
        table.append("| " + " | ".join(map(fmt, values)) + " |")
    difference = comparison["score_difference"]
    speedup = comparison["speedup"]
    env = read_json(output / "environment_manifest.json")
    text = f"""# Single Session versus Autonomous Multi Session

Status: {len(formal)} real formal attempts of {planned or "not yet scheduled"} planned; {len(development)} separate development smoke attempts. An incomplete run is an interim result. Previous cancelled version-profile experiments are excluded.

Both conditions use the exact same runtime source/image, model alias, endpoint, instructions, skills, task inputs, external tools, tool parallelism, inference settings, provider limits and aggregate root budget. The single-session condition disables only delegation and parallel session execution. The multi-session condition enables native autonomous delegation and may choose one session. Adapter code never plans or spawns on the model's behalf. RPC schemas differ because session creation is the treatment. Native base-profile identifiers in configuration select the same implementation for both groups; they are not the experimental axis.

The estimand is the intention-to-treat effect of making multiple sessions available. All attempts remain in their assigned condition regardless of actual delegation. Comparing only delegated attempts would introduce task/model-selection bias and is not the primary comparison. Distinct sessions with executed native Runs are counted; unused allocated sessions are not treated as substantive execution.

{chr(10).join(table)}

Primary paired score difference (multi minus single): {fmt(difference["estimate"])}; 95% task-cluster bootstrap interval: {difference["ci95"]}; matched tasks: {difference["n_tasks"]}. Paired speedup (single latency / multi latency): {fmt(speedup["estimate"])}; 95% interval: {speedup["ci95"]}; mutually completed score≥0.8 tasks: {speedup["n_tasks"]}. This conditional latency summary does not substitute for all-attempt quality, latency, token and failure summaries. Bootstrap uses 10,000 draws and seed 42. Small pilot coverage cannot establish general non-inferiority. Single observed attempts per condition/task cannot measure within-cell model variance.

Actual delegation counts and transport concurrency are in results/session_usage.json. If the multi-session condition mostly stays in one session, these results measure the available policy's behavior; they do not establish the performance of forced multi-session execution. Session count alone does not establish parallel execution or useful delegation.

Task manifest and image/source identities were frozen before these trials. Task/profile order is interleaved by seed 42, fresh state is used per attempt, failures are retained, and development smoke tasks are excluded from formal results. The fixed manifest was retained after the user corrected the experimental axis; some tasks have earlier cancelled-study observations. No answers, state or artifacts are transferred, and no runtime behavior was tuned against those scores. Official task initialization, provider tracing and Grader remain authoritative. Runtime latency includes initialization, descendant completion and artifact export, excluding environment startup and grading. API prices and backend weights are not independently verifiable: actual api_cost remains unknown, and planning estimates are not invoices.

Linux sandbox verified: {env.get("linux_tool_sandbox_verified")}. Rootful Docker/runc remains classified transitional by upstream, with non-root agents, read-only rootfs, dropped capabilities, no-new-privileges and Landlock/seccomp task subprocess restrictions. Existing host services can add load; the same host and concurrency limits apply to both conditions. Arbitrary shell operations hold the same conservative workspace lock in both groups. Sample size, provider load, task coverage, actual delegation frequency and aggregate budget exhaustion limit generalization.
"""
    path = output / "reports/evaluation_report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return {
        "real_trials": len(formal),
        "mock_trials": sum(r["evidence_kind"] == "mock_adapter_probe" for r in rows),
        "report": str(path),
    }
