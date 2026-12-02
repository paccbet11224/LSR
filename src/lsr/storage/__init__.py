"""Transactional SQLite persistence on a serialized background thread."""

import asyncio
import json
import os
import sqlite3
import time
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from typing import Any, TypeVar

from lsr.async_utils import run_blocking
from lsr.errors import Conflict, NotFound
from lsr.models import TRANSITIONS, Agent, Run, RunStatus, Session, now, uid

T = TypeVar("T")


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))


def load[T](row: sqlite3.Row | None, model: type[T]) -> T:
    if row is None:
        raise NotFound("Record does not exist")
    return model.model_validate_json(row["data"])


def get_run(db: sqlite3.Connection, run_id: str) -> Run:
    return load(db.execute("SELECT data FROM runs WHERE id=?", (run_id,)).fetchone(), Run)


def get_session(db: sqlite3.Connection, session_id: str) -> Session:
    return load(
        db.execute("SELECT data FROM sessions WHERE id=?", (session_id,)).fetchone(), Session
    )


def save_run(db: sqlite3.Connection, run: Run) -> None:
    db.execute(
        "UPDATE runs SET status=?,data=? WHERE id=?", (run.status, run.model_dump_json(), run.id)
    )


def save_session(db: sqlite3.Connection, session: Session) -> None:
    session.updated_at = now()
    db.execute(
        "UPDATE sessions SET status=?,data=? WHERE id=?",
        (session.status, session.model_dump_json(), session.id),
    )


def event(
    db: sqlite3.Connection,
    session: Session,
    kind: str,
    run: Run | None = None,
    payload: dict | None = None,
) -> None:
    db.execute(
        "INSERT INTO events(id,type,agent_id,session_id,run_id,correlation_id,timestamp,payload) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (
            uid(),
            kind,
            session.agent_id,
            session.id,
            run.id if run else None,
            run.correlation_id if run else None,
            now(),
            dumps(
                {
                    "process_id": os.getpid(),
                    "monotonic": time.monotonic(),
                    "parent_run_id": run.parent_run_id if run else None,
                    **(payload or {}),
                }
            ),
        ),
    )


def elapsed_event(db, run_id, kind, fallback, *, first=False):
    order = "ASC" if first else "DESC"
    row = db.execute(
        f"SELECT timestamp,payload FROM events WHERE run_id=? AND type=? ORDER BY sequence {order} LIMIT 1",
        (run_id, kind),
    ).fetchone()
    if row:
        payload = json.loads(row["payload"])
        if payload.get("process_id") == os.getpid() and "monotonic" in payload:
            return max(0, time.monotonic() - payload["monotonic"])
        fallback = row["timestamp"]
    return max(0, now() - fallback)


def transition(db: sqlite3.Connection, run: Run, target: RunStatus) -> None:
    if target not in TRANSITIONS.get(run.status, set()):
        raise Conflict(f"Illegal run transition: {run.status} -> {target}")
    previous = run.status
    run.status = target
    if target == RunStatus.RUNNING and run.started_at is None:
        run.started_at = now()
    if target in {RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELLED}:
        run.finished_at = now()
        run.usage.wall_time = elapsed_event(
            db, run.id, "run.started", run.started_at or run.created_at, first=True
        )
    save_run(db, run)
    names = {RunStatus.RUNNING: "started", RunStatus.QUEUED: "queued"}
    event(
        db,
        get_session(db, run.session_id),
        "run." + names.get(target, target.lower()),
        run,
        {
            "previous": previous,
            "status": target,
            "error_code": run.error.get("code") if run.error else None,
            "queue_duration": elapsed_event(db, run.id, "run.queued", run.created_at)
            if target == RunStatus.RUNNING
            else None,
        },
    )


def message(
    db: sqlite3.Connection,
    session_id: str,
    run_id: str,
    role: str,
    data: dict,
    message_id: str | None = None,
) -> str:
    message_id = message_id or uid()
    db.execute(
        "INSERT OR IGNORE INTO messages(id,session_id,run_id,role,data,created_at) "
        "VALUES (?,?,?,?,?,?)",
        (message_id, session_id, run_id, role, dumps(data), now()),
    )
    return message_id


def checkpoint(db: sqlite3.Connection, run_id: str) -> dict:
    """Save a safe observable boundary in the caller's existing transaction."""
    run = get_run(db, run_id)
    session = get_session(db, run.session_id)
    position = db.execute(
        "SELECT COALESCE(MAX(position),0) FROM messages WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    pending = [
        row["id"]
        for row in db.execute(
            "SELECT id FROM tool_calls WHERE run_id=? AND status!='COMPLETED'", (run_id,)
        )
    ]
    wait = db.execute("SELECT 1 FROM wait_conditions WHERE run_id=?", (run_id,)).fetchone()
    item = {
        "id": uid(),
        "run_id": run_id,
        "session_id": session.id,
        "message_position": position,
        "context_revision": session.context_revision,
        "pending_tool_call_ids": pending,
        "wait_condition_id": run_id if wait else None,
        "budget_usage": run.usage.model_dump(),
        "created_at": now(),
    }
    db.execute(
        "INSERT INTO checkpoints VALUES (?,?,?,?)", (item["id"], run_id, session.id, dumps(item))
    )
    run.checkpoint_id = item["id"]
    save_run(db, run)
    event(db, session, "checkpoint.created", run, {"usage": run.usage.model_dump()})
    return item


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.connection: sqlite3.Connection | None = None
        self.lock = asyncio.Lock()

    async def open(self) -> None:
        def initialize() -> sqlite3.Connection:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
            db.row_factory = sqlite3.Row
            try:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA busy_timeout=5000")
                migrations = sorted(
                    files("lsr.storage").joinpath("migrations").iterdir(), key=lambda p: p.name
                )
                migrations = [p for p in migrations if p.name.endswith(".sql")]
                latest = max(int(p.name.split("_", 1)[0]) for p in migrations)
                exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_version'"
                ).fetchone()
                current = (
                    (db.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] or 0)
                    if exists
                    else 0
                )
                if current > latest:
                    raise Conflict("Unsupported database schema version")
                db.execute("PRAGMA journal_mode=WAL")
                for migration in migrations:
                    version = int(migration.name.split("_", 1)[0])
                    if version > current:
                        script = migration.read_text("utf-8")
                        db.executescript(
                            "BEGIN IMMEDIATE;\n"
                            + script
                            + f"\nINSERT OR IGNORE INTO schema_version VALUES ({version});\nCOMMIT;"
                        )
                return db
            except BaseException:
                db.close()
                raise

        self.connection = await run_blocking(initialize, on_cancel=lambda db: db.close())

    async def tx(self, callback: Callable[[sqlite3.Connection], T]) -> T:
        async with self.lock:

            def execute() -> T:
                db = self.connection
                if db is None:
                    raise Conflict("Store is closed")
                db.execute("BEGIN IMMEDIATE")
                try:
                    value = callback(db)
                    db.commit()
                    return value
                except BaseException:
                    db.rollback()
                    raise

            return await run_blocking(execute)

    async def query(self, sql: str, args: tuple = ()) -> list[dict]:
        return await self.tx(lambda db: [dict(r) for r in db.execute(sql, args).fetchall()])

    async def run(self, run_id: str) -> Run:
        return await self.tx(lambda db: get_run(db, run_id))

    async def session(self, session_id: str) -> Session:
        return await self.tx(lambda db: get_session(db, session_id))

    async def agent(self, agent_id: str) -> Agent:
        return await self.tx(
            lambda db: load(
                db.execute("SELECT data FROM agents WHERE id=?", (agent_id,)).fetchone(), Agent
            )
        )

    async def close(self) -> None:
        async with self.lock:
            if self.connection is not None:
                connection = self.connection
                self.connection = None
                await run_blocking(connection.close)
