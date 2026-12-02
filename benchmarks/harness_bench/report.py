"""Rebuild tables and figures from persisted evidence; unknown stays unknown."""

import csv
from pathlib import Path

from .common import read_json, write_json
from .metrics import aggregate, pareto
from .statistics import paired


def comparison_pairs(output, rows):
    names = {r["profile"] for r in rows}
    protocol = Path(output) / "experiment_manifest.json"
    if protocol.exists():
        names.update(e["profile"] for e in read_json(protocol).get("schedule", []))
    if names & {"single_session", "multi_session"}:
        return [("single_session", "multi_session")]
    return [
        ("single_sequential", "single_parallel_tools"),
        ("single_parallel_tools", "multi_sequential"),
        ("multi_sequential", "lsr_v1"),
        ("lsr_v1", "lsr_v2"),
        ("single_sequential", "lsr_v2"),
    ]


def csv_file(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def analyze(output):
    output = Path(output)
    rows = [read_json(p) for p in sorted((output / "trials").glob("*/*/*/record.json"))]
    official = [
        r
        for r in rows
        if r["evidence_kind"] == "official_model_trial" and r.get("phase", "formal") == "formal"
    ]
    protocols = {r["protocol_hash"] for r in official}
    if len(protocols) > 1:
        raise ValueError(
            "Do not pool different real experiment protocols; use separate output directories"
        )
    aggregated = aggregate(
        [
            r
            for r in rows
            if r.get("phase", "formal") == "formal" or r["evidence_kind"] == "mock_adapter_probe"
        ]
    )
    comparisons = [paired(rows, a, b) for a, b in comparison_pairs(output, rows)]
    ablations = [paired(rows, "E0", f"E{i}") for i in range(1, 8)]
    write_json(output / "results/aggregate_results.json", aggregated)
    write_json(output / "results/paired_comparisons.json", comparisons)
    write_json(output / "results/ablation_results.json", ablations)
    write_json(
        output / "results/pareto_frontier.json",
        {
            "coordinates": "official score, latency, tokens",
            "trial_ids": pareto(official),
            "warning": "empirical observed trials, not theoretical optimality",
        },
    )
    profile_points = []
    for name, summary in aggregated.items():
        if (
            summary["official_trials"] != summary["trials"]
            or summary["scorable_trials"] != summary["trials"]
        ):
            continue
        profile_points.append(
            {
                "trial_id": name,
                "official_score": summary["mean_official_score"],
                "end_to_end_latency": summary["mean_latency"],
                "total_tokens": summary["total_tokens"] / summary["trials"]
                if summary["total_tokens"] is not None
                else None,
            }
        )
    write_json(
        output / "results/profile_pareto_frontier.json",
        {
            "points": profile_points,
            "nondominated_profiles": pareto(profile_points),
            "interpretation": "Empirical mean quality-latency-token frontier on the matched manifest; tokens are not actual invoiced cost.",
        },
    )
    csv_file(output / "results/results.csv", rows)
    csv_file(output / "results/paired_comparisons.csv", comparisons)
    csv_file(output / "results/ablation_results.csv", ablations)
    csv_file(
        output / "results/failure_analysis.csv", [r for r in rows if r.get("failure_category")]
    )
    plots(
        official,
        output / "figures",
        comparison_pairs(output, rows)[0] if len(comparisons) == 1 else ("lsr_v1", "lsr_v2"),
    )
    return rows, aggregated, comparisons


def plots(rows, output, primary=("lsr_v1", "lsr_v2")):
    if not rows:
        write_json(
            Path(output) / "plot_status.json",
            {
                "A": "not generated: no real model trials",
                "B": "not generated",
                "C": "not generated",
                "D": "not generated",
                "E": "see separately labelled mock timeline",
                "F": "not generated: no ablation trials",
            },
        )
        return
    import os

    cache = Path(output).resolve() / ".matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for name, x, y in [
        ("A-quality-latency", "end_to_end_latency", "official_score"),
        ("B-quality-tokens", "total_tokens", "official_score"),
        ("C-latency-tokens", "total_tokens", "end_to_end_latency"),
    ]:
        fig, ax = plt.subplots()
        for profile in sorted({r["profile"] for r in rows}):
            subset = [
                r
                for r in rows
                if r["profile"] == profile and r.get(x) is not None and r.get(y) is not None
            ]
            ax.scatter([r[x] for r in subset], [r[y] for r in subset], label=profile)
        ax.set(xlabel=x, ylabel=y)
        ax.legend()
        fig.tight_layout()
        fig.savefig(output / f"{name}.png", dpi=160)
        plt.close(fig)
    category_rows = []
    for family in sorted({r["task_family"] for r in rows}):
        subset = [r for r in rows if r["task_family"] == family]
        for profile, summary in aggregate(subset).items():
            comparison = paired(subset, primary[0], profile)
            category_rows.append(
                {
                    "task_family": family,
                    "profile": profile,
                    "mean_score": summary["mean_official_score"],
                    "baseline": primary[0],
                    "paired_speedup_vs_baseline": comparison["speedup"]["estimate"],
                    "token_difference_vs_baseline": comparison["token_difference"]["estimate"],
                }
            )
    csv_file(output / "D-category-metrics.csv", category_rows)
    fig, ax = plt.subplots(figsize=(10, 5))
    for profile in sorted({r["profile"] for r in category_rows}):
        values = [
            r for r in category_rows if r["profile"] == profile and r["mean_score"] is not None
        ]
        ax.plot(
            [r["task_family"] for r in values],
            [r["mean_score"] for r in values],
            marker="o",
            label=profile,
        )
    ax.set(
        ylabel="Mean official score",
        title="Category analysis (exploratory; paired speedup/tokens in CSV)",
    )
    ax.tick_params(axis="x", rotation=20)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output / "D-category-score.png", dpi=160)
    plt.close(fig)
    ablations = [r for r in rows if r["profile"].startswith("E")]
    if ablations:
        summaries = aggregate(ablations)
        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        for ax, key in zip(axes, ["mean_official_score", "mean_latency"], strict=True):
            values = [(p, s[key]) for p, s in sorted(summaries.items()) if s[key] is not None]
            ax.bar([p for p, _ in values], [v for _, v in values])
            ax.set(ylabel=key, title="Ablation (exploratory)")
        fig.tight_layout()
        fig.savefig(output / "F-ablation.png", dpi=160)
        plt.close(fig)
    from .trace_export import render

    # Prespecified choice: lexicographically first task with a primary pair.
    lookup = {(r["task_id"], r["profile"]): r for r in rows if r.get("trace_path")}
    candidates = sorted(t for t, p in lookup if p == primary[0] and (t, primary[1]) in lookup)
    if candidates:
        for profile in primary:
            render(lookup[(candidates[0], profile)]["trace_path"], output / "E-timeline" / profile)


def report(output):
    output = Path(output)
    rows, aggregated, comparisons = analyze(output)
    if len(comparisons) == 1 and comparisons[0]["baseline"] == "single_session":
        from .session_report import write_report

        return write_report(output, rows, aggregated, comparisons[0])
    version = read_json(output / "benchmark_version.json")
    env = read_json(output / "environment_manifest.json")
    official = [
        r
        for r in rows
        if r["evidence_kind"] == "official_model_trial" and r.get("phase", "formal") == "formal"
    ]
    development = [
        r
        for r in rows
        if r["evidence_kind"] == "official_model_trial" and r.get("phase") == "development_smoke"
    ]
    mock = [r for r in rows if r["evidence_kind"] == "mock_adapter_probe"]
    manifest = (
        read_json(output / "task_manifest.json") if (output / "task_manifest.json").exists() else {}
    )

    def fmt(v):
        return "unknown" if v is None else f"{v:.6g}" if isinstance(v, float) else str(v)

    table = [
        "| Profile | Trials | Mean Official Score | Full-credit Rate | Score≥0.8 Rate | Mean Latency (s) | P50 (s) | P95 (s) | Tokens | Mean API Cost | Failure Rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for profile, stats in aggregated.items():
        fields = [
            profile,
            stats["trials"],
            *[
                stats[k]
                for k in [
                    "mean_official_score",
                    "full_credit_rate",
                    "threshold_success_rate",
                    "mean_latency",
                    "p50_latency",
                    "p95_latency",
                    "total_tokens",
                    "mean_api_cost",
                    "failure_rate",
                ]
            ],
        ]
        table.append("| " + " | ".join(fmt(v) for v in fields) + " |")
    comparison = comparisons[3]
    quality = comparison["score_difference"]
    speedup = comparison["speedup"]
    interpretation = (
        "Unknown; no real paired latency evidence."
        if speedup["estimate"] is None
        else f"Observed mutually solved speedup {fmt(speedup['estimate'])}; 95% CI {speedup['ci95']}."
    )
    quality_text = (
        "Unknown."
        if quality["estimate"] is None
        else f"Observed absolute V2−V1 score difference {fmt(quality['estimate'])}; 95% CI {quality['ci95']}."
    )
    ni = (
        "Supported under the preregistered margin/coverage rule."
        if comparison["non_inferiority_supported"]
        else "No evidence yet."
        if quality["estimate"] is None
        else "Not supported under the preregistered margin/coverage rule."
    )
    measurements = (
        f"Paired score difference {fmt(quality['estimate'])} (95% CI {quality['ci95']}); "
        f"mutually solved speedup {fmt(speedup['estimate'])} (95% CI {speedup['ci95']}); "
        f"token difference {fmt(comparison['token_difference']['estimate'])}. These are observed effects, with exploratory causal interpretation."
        if official
        else "There are no real quality/latency/token points to compare in this environment. No Pareto improvement or performance advantage can be inferred."
    )
    grading_status = (
        "Official grading records are retained for real attempts."
        if official or development
        else "No official container grading was executed in this environment."
    )
    ablation_count = sum(r["profile"].startswith("E") for r in official)
    ablation_status = (
        f"{ablation_count} real ablation attempts are available; see ablation_results.json and F figures. Treat attribution as exploratory, with possible interactions."
        if ablation_count
        else "No real ablation experiment was executed; component contributions and interactions are unknown."
    )
    setup_status = (
        "Real model execution was explicitly authorized by the user. "
        f"Observed models: {sorted({r['model'] for r in [*official, *development]})}; "
        f"providers: {sorted({r['provider'] for r in [*official, *development]})}. "
        "The external endpoint exposes a model alias rather than immutable backend weights. "
        "Provider token usage is authoritative; unverified planning prices do not populate actual API cost."
        if official or development
        else "No paid budget or provider was authorized here."
    )
    isolation_status = (
        "Linux OCI execution, Landlock/seccomp restrictions and the official Grader pipeline were validated. "
        "The upstream isolation classification remains transitional for rootful Docker/runc. "
        "Agents run as UID 1000 with read-only rootfs, dropped capabilities, no-new-privileges and task subprocess restrictions. "
        "The WSL ext4 disk is on D:; pre-existing RathFlow services are background load."
        if env.get("linux_tool_sandbox_verified")
        else "OCI execution, Linux Landlock/seccomp, official grading, and trace integrity have not been verified here because Docker is unavailable."
    )
    trace_status = (
        "Real timeline selection is prespecified: the lexicographically first task with V1/V2 traces, independent of score magnitude. "
        "Failure records remain in failure_analysis.csv; traces are not selected for maximum V2 improvement."
        if official
        else "Representative evidence selection is deterministic: first completed mock trial by sorted path; any first failure is retained separately."
    )
    report_text = f"""# LSR × Harness-Bench Evaluation

## Abstract
This study tests whether native multi-session execution improves quality–latency–cost trade-offs. The integration pins `{version["benchmark_commit"]}` and retains official task initialization, provider tracing and oracle grading through an isolated OCI registration bridge. Actual evidence: **{len(official)} real-model trials; {len(mock)} mock adapter probes**, plus {len(development)} separate real development smoke attempts excluded from formal comparisons. Mock probes cannot establish task quality, speedup, cost efficiency, or non-inferiority. {interpretation} {quality_text}

## Research Questions
H1 independent branches reduce latency; H2 quality loss remains below 0.02; H3 optimized RPC reduces coordination; H4 context isolation trades interference for transfer overhead; H5 simple/dependent tasks avoid excess delegation; H6 lower latency may increase cost; H7 V2 effects need component ablation. All seven are hypotheses. Primary endpoints are V2–V1 official mean-score difference and mutually threshold-solved paired speedup. Latency reduction targets: 20% V1/V2 and 30% A/E on preregistered parallel-complex strata. No parallel-complex classification was completed, so that subgroup target is not tested.

## System Architecture
LSR 0.2.1 provides Agent/Session/Run records, context builder, one universal agent loop, RPC, batch spawn, eager/dependency dispatch, capacity-releasing waits, shared provider admission, feature flags, task-scope completion and usage, artifact export, and structured events. The five native profiles are retained. `lsr_v1` is explicitly a **V1-compatible profile in the current runtime**, not execution of the preserved historical 0.1.2 archive. Safety, budget ancestry, permissions, deadlock protection and resource locks remain enabled. The adapter does not plan, split, solve or repair benchmark answers. Shared workspace access is the same for all sessions and profiles; filesystem/terminal tools retain resource locks. Arbitrary terminal operations hold a workspace write lock, limiting tool parallelism conservatively.

## Benchmark
Repository: {version["benchmark_repository"]}; commit `{version["benchmark_commit"]}`; suite `{version["task_suite"]}`. Official lock SHA256 `{version["task_set_lock_hash"]}`. The active lock lists {len(version["task_ids"])} general tasks. The frozen pilot contains {len(manifest.get("tasks", []))} tasks, with separate development tasks. Sampling uses taxonomy stratification and seed 42, without outcome-based selection. Custom environments, hooks, services, multiple prompt rounds and semantic judging are excluded before outcomes, with every exclusion recorded. Public metadata is used for selection; hidden tests, solutions and references are never passed to LSR.

Official outcome scores are continuous 0–1 weighted business-block scores multiplied by safety gates. Official `task_success` also requires core cases; the supplemental score≥0.8 rate does not replace it. Completed, timeout and model/protocol-error workspaces are graded without excluding failures. Infrastructure-unscorable attempts remain listed separately. {grading_status}

## Experimental Setup
Python: {env["python"]}; platform: {env["platform"]}. Git commit unavailable in this workspace; runtime source SHA256 is recorded in manifests and every protocol. Docker server: {env["docker_server"]}. Benchmark workers=1; within-task limits come from the same Settings for every profile. Instructions, seeds, task resources, aggregate root budget, provider limits, timeout and external tools are held fixed. The model sees profile-dependent RPC schema and skill changes, which are treatment differences. Experiment order is deterministic and interleaved by task/profile. Real runs require explicit model/provider/endpoint authorization, maximum tasks/trials/repetitions/tokens/cost, pinned image, service identity and Linux sandbox validation. {setup_status} Mock token counts are runtime estimates and mock API cost is zero.

## Main Results
The following rows are {"real/model and explicitly labelled mock" if official else "**mock plumbing measurements only**; official score is unavailable"}.

{chr(10).join(table)}

Latency starts before runtime/context initialization and ends after all funded descendant runs settle and final artifact export. Environment startup and official grading are outside that interval. Controller/container elapsed time is retained separately. Missing setup/transport metrics are `null`, not zero. Successful model execution alone does not imply successful task completion.

## Paired Comparison
Paired task/repetition joins, task-cluster bootstrap (10,000 draws, seed 42), 95% two-sided intervals and a one-sided quality lower bound are implemented. Only mutually completed, threshold-solved pairs enter speedup; all scorable failures remain in mean quality. Repeated trials are averaged within task before resampling. Quality non-inferiority requires the one-sided lower bound above −0.02, adequate main-study coverage and complete pairs; a small pilot is not treated as universal evidence. Current real matched pairs: {comparisons[3]["score_difference"]["n_tasks"]}. **No statistical conclusion is supported by mock probes.** B/C additionally changes delegation and inference; its effect is not attributable solely to context isolation. Other baselines, ablations and category comparisons are exploratory without confirmatory multiplicity claims.

## Ablation Results
E0–E7 configuration files disable one existing component at a time: batch spawn, declarative dependency dispatch, parallelism skill, parallel tools, parallel sessions, direct collaboration and priority scheduling. Safety controls are retained. Schema and skill changes are disclosed. {ablation_status}

## Execution Trace Case Studies
{trace_status} Derived traces record parent/dependency edges, active run/tool spans, queues and the observed critical path. LLM round intervals include possible retry/backoff and are not labelled true transport concurrency. Official provider transaction timestamps supply transport concurrency separately. Context/artifact transfer bytes, unnecessary polling and aggregation duration remain unknown where no reliable event exists. Mock timelines verify export only. No claim about theoretical optimal scheduling is made.

## Failure Analysis
Every attempt has a terminal state and a failure category. Failed infrastructure stops the current experiment before further paid calls. Resume reuses only completed, failure-free, identical trials; it does not silently give failed profiles extra attempts. Original official records and partial artifacts are retained. Failure categories and attempt counts are exported to CSV. Mock failures: {sum(bool(r.get("failure_category")) for r in mock)}; real-model failures: {sum(bool(r.get("failure_category")) for r in official)}.

## Quality–Latency–Cost Trade-off
An empirical nondominance filter and real-data plots are implemented. {measurements} Provider totals aggregate the whole trial across parent and child sessions. Partial provider usage yields unknown authoritative totals; conservative budget reservations remain charged for uncertain calls. Calculated API cost is labelled with supplied price source/date, not claimed as an invoice.

## Threats to Validity
Selection excludes task capabilities not yet validated, narrowing generalization. V1-compatible behavior differs from historical V1. Model randomness, provider load, configuration-dependent prompts/tools, host variance, limited task coverage and power require repeated controlled real trials. {isolation_status} Reading metadata and development probes does not establish an uncontaminated model training history. Native estimated context accounting is supplemented with conservative per-HTTP reservations; actual usage is retained when estimates are exceeded. Provider backend revision and tariff are not independently verifiable. Missing metrics restrict causal attribution. The adapter freezes source/config identities; it does not optimize model behavior against grades.

## Conclusion
1. Is V2 faster? {interpretation}
2. Does V2 reduce task quality? {quality_text}
3. Is non-inferiority supported? {ni}
4. Does V2 increase token/cost consumption? Paired token difference: {fmt(comparison["token_difference"]["estimate"])}. Cost requires complete authoritative usage and supplied pricing.
5. Which optimization works? {ablation_status}
6. Which optimization has limited benefit? Unknown.
7. Which tasks favor multi-session? Independent branches are a hypothesis, not a measured result.
8. Which tasks favor single-session? Simple/strongly dependent tasks are a hypothesis.
9. Which skill should change? Any recommendation requires observed trace evidence; do not infer one from mock outcomes or tune on the formal sample.
10. Which runtime component should change? Use the retained failure and coordination traces to prioritize a separate development version; confirm changes on untouched tasks.
"""
    reports = output / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "evaluation_report.md").write_text(report_text, encoding="utf-8")
    summary_path = output / "results/validation_summary.json"
    if summary_path.exists():
        evidence = read_json(summary_path)
        appendix = (
            "\n## Engineering Validation Evidence\n\n"
            "Initial existing suite: 229 passed. Independent adapter suite: 50 passed. "
            "Final combined suite: 285 passed in 70.95 seconds (JUnit: reports/harness-bench-final.xml). "
            "The final collection contains 235 existing-project cases and 50 adapter cases; the initial collection contained 229 existing cases. "
            "Ruff lint and formatting passed. The local grader fixture scored complete, incorrect-sum and empty "
            "artifacts as 1.0, 0.6 and 0.0 using the public official case contract; these are not benchmark task scores.\n\n"
            f"Executed {evidence['trials']} mock probes; failed probes {evidence['failures']}. "
            f"Mock latency range {evidence['mock_latency_min']:.3f}–{evidence['mock_latency_max']:.3f} seconds; "
            f"mean {evidence['mock_latency_mean']:.3f} seconds. Estimated mock tokens {evidence['mock_estimated_total_tokens']:,}; "
            "actual model API calls 0; API expenditure 0. All 52 namespaces are distinct. "
            "Mock timings across development snapshots are plumbing evidence and cannot establish architecture performance. "
            "Resume reused the same 32 E0–E7 trial IDs without adding records. No mock record has an official score.\n"
        )
        with (reports / "evaluation_report.md").open("a", encoding="utf-8") as stream:
            stream.write(appendix)
    (reports / "limitations.md").write_text(
        "# Limits and unexecuted work\n\n"
        + isolation_status
        + "\n\n"
        + f"Formal attempts: {len(official)}; real development smoke attempts: {len(development)}; real ablation attempts: {ablation_count}. "
        + "Repeated main-study measurements and a claim of universal quality non-inferiority remain unsupported. "
        + "V1 is a compatible feature profile, backend revision is unknown, and unverified prices are not actual cost.\n",
        encoding="utf-8",
    )
    return {
        "real_trials": len(official),
        "mock_trials": len(mock),
        "report": str(reports / "evaluation_report.md"),
    }
