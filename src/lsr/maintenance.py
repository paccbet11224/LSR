"""Offline, recoverable task cleanup. Never starts providers or recovery workers."""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from lsr.app import AgentRuntime, DatabaseLease
from lsr.models import TERMINAL, Run, RunStatus, Session, SessionStatus, now
from lsr.storage import event, save_session


def clear_tasks(database: Path) -> dict:
    """Cancel unfinished work and archive Sessions, retaining history and a backup."""
    database = database.resolve()
    if not database.is_file():
        return {"database": str(database), "archived": 0, "cancelled": 0}
    lease = DatabaseLease(database)
    lease.acquire()  # Fail before modifying anything if a runtime still owns the DB.
    try:
        with closing(sqlite3.connect(database, isolation_level=None)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            backup_dir = database.parent / "task-backups"
            backup_dir.mkdir(exist_ok=True)
            backup = backup_dir / (
                datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8] + ".sqlite3"
            )
            with closing(sqlite3.connect(backup)) as saved:
                db.backup(saved)
                if saved.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Task backup failed integrity verification")
            # Do not enter AgentRuntime: entering would recover and dispatch old work.
            app = AgentRuntime()
            db.execute("BEGIN IMMEDIATE")
            try:
                sessions = {
                    row["id"]: Session.model_validate_json(row["data"])
                    for row in db.execute("SELECT id,data FROM sessions")
                }
                runs = [
                    Run.model_validate_json(row["data"])
                    for row in db.execute("SELECT data FROM runs")
                ]

                def depth(run):
                    current = sessions[run.session_id]
                    visited = set()
                    while current.parent_session_id in sessions and current.id not in visited:
                        visited.add(current.id)
                        current = sessions[current.parent_session_id]
                    return len(visited)

                cancelled = 0
                # Settle descendant reservations before their parents.
                for run in sorted(runs, key=depth, reverse=True):
                    if run.status not in TERMINAL:
                        app.finish_in_transaction(
                            db,
                            run.id,
                            RunStatus.CANCELLED,
                            error={
                                "code": "cancelled",
                                "message": "User cleared all project tasks",
                            },
                        )
                        cancelled += 1
                archived = 0
                for session in sessions.values():
                    if session.status != SessionStatus.ARCHIVED:
                        session.status = SessionStatus.ARCHIVED
                        save_session(db, session)
                        event(
                            db, session, "session.archived", payload={"reason": "user_clear_tasks"}
                        )
                        archived += 1
                # Preserve the outbox records without replaying old task replies at restart.
                db.execute(
                    "UPDATE channel_outputs SET delivered_at=? WHERE delivered_at IS NULL", (now(),)
                )
                if db.execute(
                    "SELECT 1 FROM runs WHERE status NOT IN ('SUCCEEDED','FAILED','CANCELLED')"
                ).fetchone():
                    raise RuntimeError("Unfinished tasks remain")
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Task cleanup failed consistency verification")
                db.commit()
            except BaseException:
                db.rollback()
                raise
        return {
            "database": str(database),
            "archived": archived,
            "cancelled": cancelled,
            "backup": str(backup),
        }
    finally:
        lease.release()
