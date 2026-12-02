"""One wait-for graph for explicit dependencies, durable waits and Single Writer edges."""

import json

from lsr.errors import Deadlock
from lsr.models import TERMINAL
from lsr.storage import get_run


def validate_graph(db, extra: dict[str, list[str]] | None = None):
    live = {
        row["id"]
        for row in db.execute(
            "SELECT id FROM runs WHERE status NOT IN ('SUCCEEDED','FAILED','CANCELLED')"
        )
    }
    graph = {rid: [] for rid in live}
    for row in db.execute("SELECT * FROM run_dependencies"):
        if row["run_id"] in live and row["dependency_id"] in live:
            graph[row["run_id"]].append(row["dependency_id"])
    for row in db.execute("SELECT * FROM wait_conditions"):
        if row["run_id"] in live:
            graph[row["run_id"]].extend(
                rid for rid in json.loads(row["data"])["run_ids"] if rid in live
            )
    previous = {}
    for row in db.execute(
        "SELECT id,session_id FROM runs WHERE status NOT IN ('SUCCEEDED','FAILED','CANCELLED') ORDER BY rowid"
    ):
        if row["session_id"] in previous:
            graph[row["id"]].append(previous[row["session_id"]])
        previous[row["session_id"]] = row["id"]
    for rid, targets in (extra or {}).items():
        graph.setdefault(rid, []).extend(t for t in targets if t in live)
    colors = {}
    for start in graph:
        stack = [(start, False)]
        while stack:
            node, exiting = stack.pop()
            if exiting:
                colors[node] = 2
            elif colors.get(node) == 1:
                raise Deadlock("Dependencies, waits and session writers contain a cycle")
            elif colors.get(node) != 2:
                colors[node] = 1
                stack.append((node, True))
                stack.extend((target, False) for target in graph.get(node, []))


def readiness(db, run):
    targets = [get_run(db, rid) for rid in run.depends_on]
    if any(r.status not in TERMINAL for r in targets):
        return "BLOCKED"
    if not run.accept_dependency_failures and any(r.status != "SUCCEEDED" for r in targets):
        return "FAILED"
    return "READY"
