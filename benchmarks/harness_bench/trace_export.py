"""Derived concurrency is computed separately at run, request and tool levels."""

import json
from pathlib import Path

from lsr.tracing import analyze, peak

from .common import write_json


def summarize(path, window=None):
    events = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    result = analyze(events)
    requests, intervals = {}, []
    for e in events:
        rid = e.get("run_id")
        if e["type"] == "llm.request.started":
            requests[rid] = e["timestamp"]
        if e["type"] in {"llm.request.completed", "llm.request.failed"} and rid in requests:
            intervals.append((requests.pop(rid), e["timestamp"]))
    # Runtime round intervals can include retry backoff/admission; never label them transport concurrency.
    result["llm_round_intervals"] = intervals
    result["peak_concurrent_llm_rounds"] = peak(intervals)
    result["peak_concurrent_llm_requests"] = None
    observed_window = window or result["wall_seconds"]
    for label, spans in [
        ("run", result["active_run_intervals"]),
        ("tool", result["tool_intervals"]),
        ("llm_round", intervals),
    ]:
        result["average_" + label + "_concurrency"] = (
            sum(b - a for a, b in spans) / observed_window if observed_window else None
        )
    names = [
        e["payload"].get("tool_name", "").replace("session_", "session.", 1)
        for e in events
        if e["type"] == "tool.call.completed"
    ]
    result["orchestration"] = {
        "delegate_count": names.count("session.delegate"),
        "batch_spawn_count": names.count("session.spawn_batch"),
        "individual_spawn_count": names.count("session.spawn"),
        "wait_calls": names.count("session.wait"),
        "wait_any_count": sum(
            e["type"] == "wait.registered" and e["payload"].get("mode") == "any" for e in events
        ),
        "wait_all_count": sum(
            e["type"] == "wait.registered" and e["payload"].get("mode") == "all" for e in events
        ),
        "declared_dependency_edges": len(result["dependency_edges"]),
        "provider_retries": sum(e["type"] == "llm.retry" for e in events),
        "context_transfer_bytes": None,
        "artifact_transfer_bytes": None,
        "aggregation_duration": None,
        "unnecessary_polling": None,
        "orchestrator_llm_calls": None,
        "orchestrator_llm_time": None,
    }
    return result


def provider_intervals(path, window):
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    intervals = [
        (r["started_epoch"], r["finished_epoch"])
        for r in rows
        if r.get("outcome") != "local_turn_limit_rejection" and r.get("finished_epoch") is not None
    ]
    return {
        "peak_concurrent_llm_requests": peak(intervals),
        "llm_transport_intervals": intervals,
        "average_llm_transport_concurrency": sum(e - s for s, e in intervals) / window
        if window
        else None,
        "partial_provider_transactions": sum(not r.get("complete") for r in rows),
    }


def render(path, output):
    import os

    cache = Path(output).resolve() / ".matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    result = summarize(path)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "trace-analysis.json", result)
    fig, ax = plt.subplots(figsize=(10, 4))
    spans = result["active_run_intervals"]
    origin = min((s for s, _ in spans), default=0)
    for i, (s, e) in enumerate(spans):
        ax.barh(i, e - s, left=s - origin)
    ax.set(
        xlabel="Seconds from first observed run start",
        ylabel="Observed active run segment",
        title="Recorded run intervals (mock when source is mock)",
    )
    fig.tight_layout()
    fig.savefig(output / "session-timeline.png", dpi=150)
    plt.close(fig)
    edges = result["parent_child_edges"]
    graph = [
        "digraph observed {",
        'label="Observed parent and dependency edges; not optimal scheduling";',
    ]
    graph += [f'"{e["parent_run_id"]}" -> "{e["child_run_id"]}" [label="parent"];' for e in edges]
    graph += [
        f'"{e["from"]}" -> "{e["to"]}" [label="dependency"];' for e in result["dependency_edges"]
    ]
    (output / "dependencies.dot").write_text("\n".join([*graph, "}"]), encoding="utf-8")
    return result
