"""Hierarchical resource reservations; caller and descendants share finite allocations."""

import json
import sqlite3

from lsr.errors import BudgetExceeded
from lsr.models import TERMINAL, Budget, Run
from lsr.storage import dumps, get_run

DIMENSIONS = {
    "steps": "max_steps",
    "llm_calls": "max_llm_calls",
    "tool_calls": "max_tool_calls",
    "input_tokens": "max_input_tokens",
    "output_tokens": "max_output_tokens",
    "total_tokens": "max_total_tokens",
    "child_sessions_created": "max_child_sessions",
}


def allocations(db: sqlite3.Connection, run_id: str) -> dict[str, int]:
    total = dict.fromkeys(DIMENSIONS, 0)
    for row in db.execute(
        "SELECT * FROM budget_reservations WHERE parent_run_id=?", (run_id,)
    ).fetchall():
        recorded = json.loads(row["data"])
        child = get_run(db, row["child_run_id"])
        nested = allocations(db, child.id) if not row["settled"] else {}
        for key in DIMENSIONS:
            value = recorded.get(key, 0)
            if not row["settled"]:
                value = max(value, getattr(child.usage, key) + nested[key])
            total[key] += value
    return total


def remaining(db: sqlite3.Connection, run: Run) -> dict[str, int]:
    reserved = allocations(db, run.id)
    return {
        key: getattr(run.budget, cap) - getattr(run.usage, key) - reserved[key]
        for key, cap in DIMENSIONS.items()
    }


def enforce_ancestry(db: sqlite3.Connection, run: Run) -> None:
    """A known provider overrun anywhere in a funded subtree stops new sibling work."""
    current = run
    while True:
        if any(value < 0 for value in remaining(db, current).values()):
            raise BudgetExceeded("Run or ancestor resource allocation is exhausted")
        parent = db.execute(
            "SELECT parent_run_id FROM budget_reservations WHERE child_run_id=?", (current.id,)
        ).fetchone()
        if not parent:
            return
        current = get_run(db, parent["parent_run_id"])


def reserve(db: sqlite3.Connection, parent: Run, child: Run) -> None:
    available = remaining(db, parent)
    requested = {key: getattr(child.budget, cap) for key, cap in DIMENSIONS.items()}
    if any(requested[key] > available[key] for key in DIMENSIONS):
        raise BudgetExceeded("Child allocation exceeds caller's remaining budget")
    db.execute(
        "INSERT INTO budget_reservations(child_run_id,parent_run_id,data) VALUES (?,?,?)",
        (child.id, parent.id, dumps(requested)),
    )


def default_child_budget(db: sqlite3.Connection, parent: Run) -> Budget:
    available = remaining(db, parent)
    # Keep half for the caller's continuation; finite allocations flow down the tree.
    values = {cap: max(0, available[key] // 2) for key, cap in DIMENSIONS.items()}
    if any(
        values[cap] <= 0
        for key, cap in DIMENSIONS.items()
        if key not in {"tool_calls", "child_sessions_created"}
    ):
        raise BudgetExceeded("Insufficient budget to delegate")
    return Budget(
        **values,
        timeout_seconds=parent.budget.timeout_seconds,
    )


def settle(db: sqlite3.Connection, child_id: str) -> None:
    """Only settle terminal subtrees, retaining caps for still-active descendants."""
    child = get_run(db, child_id)
    if child.status not in TERMINAL:
        return
    unresolved = db.execute(
        "SELECT 1 FROM budget_reservations WHERE parent_run_id=? AND settled=0", (child_id,)
    ).fetchone()
    if unresolved:
        return
    row = db.execute(
        "SELECT parent_run_id FROM budget_reservations WHERE child_run_id=?", (child_id,)
    ).fetchone()
    if row:
        subtree = allocations(db, child_id)
        actual = {key: getattr(child.usage, key) + subtree[key] for key in DIMENSIONS}
        db.execute(
            "UPDATE budget_reservations SET data=?,settled=1 WHERE child_run_id=?",
            (dumps(actual), child_id),
        )
        settle(db, row["parent_run_id"])
