import sqlite3
from pathlib import Path

import pytest

from lsr import AgentRuntime, RunStatus
from lsr.app import DatabaseLease
from lsr.channels.dashboard import DashboardSnapshot
from lsr.errors import Conflict
from lsr.maintenance import clear_tasks
from lsr.providers.mock import MockProvider

from .helpers import status


async def test_clear_archives_tasks_preserves_backup_and_does_not_restart_work(settings):
    database = settings.storage.database_path
    config = database.parent / "config-sentinel.toml"
    config.write_text("keep-api-config", encoding="utf-8")
    async with AgentRuntime(settings, provider=MockProvider(delay=2)) as app:
        session = await app.create_session("old task")
        run = await app.send(session.id, "work")
        await status(app, run.id, {RunStatus.RUNNING})
        await app.send(session.id, "queued work")
        workspace = app.workspace.root / session.workspace_id
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "keep.txt").write_text("keep result", encoding="utf-8")
    result = clear_tasks(database)
    assert result["archived"] == 1 and result["cancelled"] == 2
    with sqlite3.connect(result["backup"]) as backup:
        assert (
            backup.execute("SELECT COUNT(*) FROM sessions WHERE status!='ARCHIVED'").fetchone()[0]
            == 1
        )
    assert config.read_text("utf-8") == "keep-api-config"
    assert (workspace / "keep.txt").read_text("utf-8") == "keep result"
    provider = MockProvider()
    async with AgentRuntime(settings, provider=provider) as app:
        assert not (await DashboardSnapshot.load(app.store, app.agent.id)).tasks
        archived = await DashboardSnapshot.load(app.store, app.agent.id, include_archived=True)
        assert len(archived.tasks) == 1 and archived.tasks[0].run.status == RunStatus.CANCELLED
        assert not provider.requests
        assert not await app.pending_outputs()
        assert not await app.store.query("SELECT 1 FROM llm_reservations")
        new = await app.create_session("fresh task")
        new_run = await app.send(new.id, "new work")
        await app.wait([new_run.id], timeout=3)
        assert (await app.store.run(new_run.id)).status == RunStatus.SUCCEEDED


async def test_clear_refuses_live_database_before_making_backup(settings):
    async with AgentRuntime(settings) as app:
        await app.create_session("active")
        with pytest.raises(Conflict):
            clear_tasks(settings.storage.database_path)
        assert not (settings.storage.database_path.parent / "task-backups").exists()
        assert len((await DashboardSnapshot.load(app.store, app.agent.id)).tasks) == 1


def test_clear_missing_database_does_not_create_runtime_state(tmp_path):
    database = tmp_path / "not-created/state.sqlite3"
    assert clear_tasks(database)["cancelled"] == 0
    assert not database.parent.exists()
    # No lock remains on a path which does exist.
    existing = tmp_path / "empty.sqlite3"
    existing.touch()
    lease = DatabaseLease(Path(existing))
    lease.acquire()
    lease.release()
