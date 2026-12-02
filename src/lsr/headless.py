"""Stable task-scope API for benchmark adapters and non-interactive integrations."""

import asyncio
import json
from pathlib import Path

from lsr.async_utils import run_blocking
from lsr.errors import PermissionDenied, ValidationError
from lsr.models import TERMINAL, Agent, Run, Session, uid
from lsr.storage import get_session, save_session


class TaskAPI:
    def __init__(self, runtime):
        self.runtime = runtime

    async def submit(self, instruction: str, inputs: list[Path] | None = None) -> Run:
        app = self.runtime
        # Reject invalid attachments before allocating durable identities or sessions.
        prepared, seen = [], set()
        for source in inputs or []:
            source = Path(source)
            if source.is_symlink() or source.is_junction() or not source.is_file():
                raise ValidationError("Authorized inputs must be ordinary files")
            if source.name in seen:
                raise ValidationError("Input file names must be unique")
            seen.add(source.name)

            def read_bounded(source=source):
                with source.open("rb") as stream:
                    return stream.read(app.settings.runtime.max_file_bytes + 1)

            content = await run_blocking(read_bounded)
            if len(content) > app.settings.runtime.max_file_bytes:
                raise ValidationError("Input file size limit exceeded")
            prepared.append((source.name, content.decode("utf-8")))
        # A fresh identity and namespace prevents benchmark samples from sharing memory.
        agent = Agent(
            **app.agent.model_dump(exclude={"id", "memory_namespace"}), memory_namespace=uid()
        )
        session = Session(
            agent_id=agent.id,
            title=instruction[:100],
            objective=instruction,
            budget=app.settings.budget,
            tool_permissions=agent.default_tool_permissions,
            enabled_skills=agent.default_skills,
        )

        def create(db):
            if not app.accepting:
                from lsr.errors import Conflict

                raise Conflict("Runtime is not accepting work")
            db.execute("INSERT INTO agents VALUES (?,?)", (agent.id, agent.model_dump_json()))
            app.rpc.insert_session(db, session)

        await app.store.tx(create)
        for name, content in prepared:
            app.workspace.write(session.workspace_id, name, content)
        return await app.send(session.id, instruction)

    async def inspect(self, root_run_id: str) -> list[Run]:
        rows = await self.runtime.store.query(
            "WITH RECURSIVE scope(id) AS (SELECT ? UNION ALL SELECT b.child_run_id FROM budget_reservations b JOIN scope s ON b.parent_run_id=s.id) SELECT r.data FROM runs r JOIN scope s ON s.id=r.id ORDER BY r.rowid",
            (root_run_id,),
        )
        return [Run.model_validate_json(row["data"]) for row in rows]

    async def wait(self, root_run_id: str, timeout: float | None = None) -> dict:
        app = self.runtime
        wake = asyncio.Event()
        app.coordinator.waiters.add(wake)
        try:
            async with asyncio.timeout(timeout):
                while True:
                    wake.clear()
                    runs = await self.inspect(root_run_id)
                    if not runs:
                        await app.store.run(root_run_id)  # structured NotFound
                    if all(run.status in TERMINAL for run in runs):
                        break
                    if any(run.status in {"SUSPENDED", "INTERRUPTED"} for run in runs):
                        break
                    await wake.wait()
        except TimeoutError:
            pass
        finally:
            app.coordinator.waiters.discard(wake)
        runs = await self.inspect(root_run_id)
        root = await app.store.run(root_run_id)
        completed = all(run.status in TERMINAL for run in runs)
        succeeded = completed and all(run.status == "SUCCEEDED" for run in runs)
        return {
            "root_run_id": root_run_id,
            "session_id": root.session_id,
            "profile": app.settings.profile,
            "features": app.features.model_dump(),
            "completed": completed,
            "succeeded": succeeded,
            "status": "SUCCEEDED" if succeeded else "FAILED" if completed else "INCOMPLETE",
            "result": root.result,
            "runs": [run.model_dump(mode="json") for run in runs],
            "usage": {
                field: sum(getattr(run.usage, field) for run in runs)
                for field in [
                    "llm_calls",
                    "tool_calls",
                    "input_tokens",
                    "output_tokens",
                    "total_tokens",
                    "cached_tokens",
                ]
            },
        }

    async def cancel(self, root_run_id: str):
        # Scope is based on funding edges, including delegated runs in reused sessions.
        await self.runtime.coordinator.cancel_many([root_run_id], task_scope=True, join_tasks=True)

    async def artifacts(self, root_run_id: str) -> list[dict]:
        result = []
        for run in await self.inspect(root_run_id):
            rows = await self.runtime.store.query(
                "SELECT data FROM artifacts WHERE run_id=? ORDER BY rowid", (run.id,)
            )
            result.extend(json.loads(row["data"]) for row in rows)
        return result

    async def export(self, root_run_id: str, output: Path, trace: Path):
        from lsr.tracing import analyze

        result = await self.wait(root_run_id, timeout=0)
        result["artifacts"] = await self.artifacts(root_run_id)
        artifact_directory = Path(output).parent / (Path(output).stem + "-artifacts")
        for artifact in result["artifacts"]:
            artifact_directory.mkdir(parents=True, exist_ok=True)
            path = artifact_directory / (artifact["artifact_id"] + ".txt")
            content = artifact.get("content", "")
            text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
            await run_blocking(path.write_bytes, text.encode("utf-8"))
            artifact["exported_path"] = str(path.resolve())
        scope = {run["id"] for run in result["runs"]}
        sessions = {run["session_id"] for run in result["runs"]}
        events, cursor = [], 0
        while batch := await self.runtime.events.read(cursor):
            cursor = batch[-1]["sequence"]
            events.extend(
                row
                for row in batch
                if row["run_id"] in scope or row["run_id"] is None and row["session_id"] in sessions
            )
        result["analysis"] = analyze(
            events,
            self.runtime.coordinator.limit,
            self.runtime.settings.runtime.max_concurrent_tool_calls,
        )
        output, trace = Path(output), Path(trace)
        for path in [output, trace]:
            path.parent.mkdir(parents=True, exist_ok=True)
        trace.write_text(
            "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8"
        )
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

    async def grant_workspace(self, source_session_id: str, target_session_id: str):
        """Trusted host grant; models cannot extend their own resource scope."""

        def grant(db):
            source, target = get_session(db, source_session_id), get_session(db, target_session_id)
            if source.agent_id != target.agent_id:
                raise PermissionDenied("Cross-agent workspace grants are forbidden")
            target.shared_workspace_ids = list(
                dict.fromkeys(target.shared_workspace_ids + [source.workspace_id])
            )
            save_session(db, target)

        await self.runtime.store.tx(grant)
