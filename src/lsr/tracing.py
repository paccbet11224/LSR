"""Analyze observed execution intervals, without summing nested wall-clock spans."""

import argparse
import json
from pathlib import Path


def union_duration(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return sum(end - start for start, end in merged)


def peak(intervals):
    active = maximum = 0
    for _, change in sorted(
        [(start, 1) for start, _ in intervals] + [(end, -1) for _, end in intervals]
    ):
        active += change
        maximum = max(maximum, active)
    return maximum


def observed_path(events):
    """Longest recorded causal event path; join parallel spans with max, never sum."""
    last, terminal, state, waits = {}, {}, {}, {}
    distance, predecessor, rows = {}, {}, {}
    for row in events:
        rid, seq, data = row["run_id"], row["sequence"], row["payload"]
        if not rid:
            continue
        rows[seq] = row
        candidates = []

        def connect(source, count_time=True, data=data, row=row, candidates=candidates):
            if source is not None and source in distance:
                previous = rows[source]
                same_process = data.get("process_id") == previous["payload"].get("process_id")
                elapsed = (
                    data.get("monotonic", row["timestamp"])
                    - previous["payload"].get("monotonic", previous["timestamp"])
                    if same_process
                    else row["timestamp"] - previous["timestamp"]
                )
                candidates.append((distance[source] + max(0, elapsed) * count_time, source))

        connect(last.get(rid), state.get(rid) != "waiting")
        parent = data.get("parent_run_id")
        if rid not in last and parent:
            connect(last.get(parent))
        kind = row["type"]
        if kind == "wait.registered":
            waits[rid] = data.get("run_ids", [])
        if kind == "dependency.ready":
            for dep in data.get("dependency_ids", []):
                connect(terminal.get(dep))
        if kind == "run.resumed":
            completed = [terminal[t] for t in waits.get(rid, []) if t in terminal]
            for source in completed:
                connect(source)
            if not completed:
                connect(last.get(rid))  # elapsed timeout or external wakeup
            state[rid] = "queued"
        if kind == "run.waiting":
            state[rid] = "waiting"
        if kind in {"run.succeeded", "run.failed", "run.cancelled"}:
            terminal[rid] = seq
        distance[seq], predecessor[seq] = max(candidates, default=(0, None), key=lambda x: x[0])
        last[rid] = seq
    if not distance:
        return [], [], 0
    node = max(distance, key=distance.get)
    duration = distance[node]
    path = []
    while node is not None:
        path.append(node)
        node = predecessor[node]
    path.reverse()
    run_path = []
    for seq in path:
        if not run_path or run_path[-1] != rows[seq]["run_id"]:
            run_path.append(rows[seq]["run_id"])
    return run_path, path, duration


def analyze(events, run_capacity=None, tool_capacity=None):
    events = sorted(events, key=lambda e: e["sequence"])
    anchors = {}
    normalized = []
    for row in events:
        payload = row["payload"]
        stamp = row["timestamp"]
        if "process_id" in payload and "monotonic" in payload:
            wall, mono = anchors.setdefault(payload["process_id"], (stamp, payload["monotonic"]))
            stamp = wall + payload["monotonic"] - mono
        normalized.append({**row, "timestamp": stamp})
    events = normalized
    by_run, intervals, started, dependencies, parents = {}, [], {}, [], {}
    tool_intervals, tools, waits = [], {}, {}
    queue = rate = waiting = 0.0
    for row in events:
        rid, stamp, kind, data = row["run_id"], row["timestamp"], row["type"], row["payload"]
        if not rid:
            continue
        by_run.setdefault(rid, []).append(row)
        if data.get("parent_run_id"):
            parents[rid] = data["parent_run_id"]
        if kind == "dependency.ready":
            dependencies.extend((dep, rid) for dep in data["dependency_ids"])
        if kind in {"run.started", "run.execution.resumed"}:
            started[rid] = stamp
            queue += data.get("queue_duration") or 0
        elif kind in {
            "run.waiting",
            "run.succeeded",
            "run.failed",
            "run.cancelled",
            "run.interrupted",
            "run.suspended",
            "run.execution.paused",
        }:
            if rid in started:
                intervals.append((started.pop(rid), stamp))
        if kind == "run.waiting":
            waits[rid] = stamp
        elif kind == "run.resumed" and rid in waits:
            waiting += stamp - waits.pop(rid)
        if kind == "llm.admitted":
            rate += data.get("queue_duration", 0)
        call = (rid, data.get("tool_call_id"))
        if kind == "tool.execution.started" and data.get("resource_class") == "io":
            tools[call] = stamp
        elif kind == "tool.execution.completed" and call in tools:
            tool_intervals.append((tools.pop(call), stamp))
    wall = (events[-1]["timestamp"] - events[0]["timestamp"]) if events else 0
    chain, critical_events, critical_duration = observed_path(events)
    return {
        "wall_seconds": wall,
        "parent_child_edges": [{"parent_run_id": p, "child_run_id": c} for c, p in parents.items()],
        "dependency_edges": [{"from": a, "to": b} for a, b in dependencies],
        "active_run_intervals": intervals,
        "tool_intervals": tool_intervals,
        "peak_concurrent_runs": peak(intervals),
        "peak_concurrent_tools": peak(tool_intervals),
        "run_busy_union_seconds": union_duration(intervals),
        "tool_busy_union_seconds": union_duration(tool_intervals),
        "run_slot_seconds": sum(b - a for a, b in intervals),
        "run_utilization": sum(b - a for a, b in intervals) / (wall * run_capacity)
        if wall and run_capacity
        else None,
        "tool_utilization": sum(b - a for a, b in tool_intervals) / (wall * tool_capacity)
        if wall and tool_capacity
        else None,
        "queue_seconds": queue,
        "rate_limit_queue_seconds": rate,
        "llm_capacity_queue_seconds": sum(
            e["payload"].get("capacity_queue_duration", 0)
            for e in events
            if e["type"] == "llm.request.started"
        ),
        "wait_seconds": waiting,
        "dependency_wait_seconds": sum(
            e["payload"].get("duration", 0) for e in events if e["type"] == "dependency.ready"
        ),
        "observed_critical_path": chain,
        "observed_critical_path_events": critical_events,
        "observed_critical_path_seconds": critical_duration,
        "coordination_seconds": sum(
            e["payload"].get("duration", 0)
            for e in events
            if e["type"] == "tool.call.completed"
            and e["payload"].get("tool_name", "").startswith("session")
            and "wait" not in e["payload"].get("tool_name", "")
            and e["payload"].get("tool_name", "") not in {"session.delegate", "session_delegate"}
        )
        + sum(e["payload"].get("duration", 0) for e in events if e["type"] == "delegate.admitted"),
        "llm_round_trips": sum(e["type"] in {"llm.request.started", "llm.retry"} for e in events),
        "llm_inference_rounds": sum(e["type"] == "llm.request.started" for e in events),
        "interpretation": "Observed blocking chain and union of recorded spans; not a theoretically optimal schedule. Slot seconds are aggregate occupancy, not elapsed time.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            analyze(
                [json.loads(line) for line in args.trace.read_text(encoding="utf-8").splitlines()]
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
