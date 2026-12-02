"""Native V2 agent work, with chronological sources and disposable query snapshots.

This adapter chooses no project, worker, memory layout, or decomposition. Both
conditions use one persistent root; only V2 exposes native session delegation.
"""

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path

from pydantic import Field

from lsr import AgentRuntime
from lsr.async_utils import run_blocking
from lsr.config import StorageConfig
from lsr.errors import NotFound, PermissionDenied
from lsr.models import DEFAULT_PERMISSIONS, Budget, Record
from lsr.skills import SkillLoader
from lsr.tools.registry import ToolDefinition
from lsr.tracing import analyze

from .__main__ import write_json
from .protocol import canonical, fingerprint

VERSION = "realmem-autonomous-v2-1"
CONDITIONS = ("single_session", "multi_session_v2")
SKILLS = Path(__file__).parent / "skills"
ROOT_OBJECTIVE = "Maintain evolving personal knowledge across observations; answer each query using available historical evidence."


def code_hash():
    root = Path(__file__).resolve().parents[2]
    paths = sorted(
        p
        for base in (root / "src/lsr", root / "benchmarks/realmem")
        for p in base.rglob("*")
        if p.suffix in {".py", ".md", ".json"}
    )
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def configured(source, condition, directory):
    if condition not in CONDITIONS:
        raise ValueError("Unknown condition")
    s = source.model_copy(deep=True)
    s.profile = "lsr_v2"
    s.feature_flags = (
        {}
        if condition == "multi_session_v2"
        else {
            "delegation": False,
            "parallel_sessions": False,
        }
    )
    s.skills.directory = SKILLS
    # Agent instructions are shared by all native child Sessions, whose skill
    # selection is otherwise independent of the parent's enabled_skills.
    s.agent.instructions = SkillLoader(SKILLS).load("realmem-work")["instructions"]
    s.agent.default_skills = ["session-orchestration"]
    s.agent.default_tool_permissions = DEFAULT_PERMISSIONS - {
        "workspace:read",
        "workspace:write",
    } | {"source:read"}
    s.agent.policy = {"allowed_models": [s.llm.model]}
    s.agent.memory_namespace = "realmem"
    s.runtime.final_output_format = "json_object"
    s.runtime.context_tokens = 64000
    s.runtime.output_tokens = 4096
    s.runtime.recent_messages = 100
    s.runtime.max_concurrent_runs = 3
    s.runtime.max_concurrent_llm_calls = 3
    s.runtime.max_active_sessions = 128
    # Lifetime capacity must accommodate a long episode, not just one event.
    s.runtime.max_child_sessions_per_session = 128
    s.runtime.max_session_depth = 4
    s.budget = Budget(
        max_steps=40,
        max_llm_calls=40,
        max_tool_calls=120,
        max_input_tokens=800000,
        max_output_tokens=64000,
        max_total_tokens=864000,
        timeout_seconds=600.0,
        max_child_sessions=8,
    )
    s.llm.temperature = 0
    s.llm.timeout = 120
    s.llm.max_retries = 2
    s.llm.response_format = None  # Native tools + runtime final JSON validation.
    s.storage = StorageConfig(
        database_path=directory / "state.sqlite3",
        workspace_path=directory / "workspaces",
        artifact_path=directory / "artifacts",
    )
    return s


class Search(Record):
    query: str = Field(min_length=1, max_length=300)
    limit: int = Field(default=8, ge=1, le=30)
    dialogue: int | None = Field(default=None, ge=1)


class Read(Record):
    dialogue: int = Field(ge=1)
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=16000, ge=1, le=32000)


def register_sources(app):
    async def authorize(ctx):
        if ctx.agent_id != app.agent.id:
            raise PermissionDenied("Sources belong to another episode")

    async def search(ctx, args):
        await authorize(ctx)
        words = list(dict.fromkeys(re.findall(r"\w+", args.query, flags=re.UNICODE)))
        if not words:
            return {"matches": []}
        expression = " OR ".join('"' + word.replace('"', '""') + '"' for word in words)
        rows = await app.store.query(
            "SELECT source_ref,dialogue,speaker,substr(content,1,1400) AS preview "
            "FROM realmem_source_fts WHERE realmem_source_fts MATCH ? "
            + ("AND dialogue=? " if args.dialogue else "")
            + "ORDER BY bm25(realmem_source_fts),source_ref LIMIT ?",
            (expression, *([args.dialogue] if args.dialogue else []), args.limit),
        )
        return {"matches": rows, "retrieval": "lexical_BM25_OR_terms"}

    async def read(ctx, args):
        await authorize(ctx)
        rows = await app.store.query(
            "SELECT text FROM realmem_dialogues WHERE number=?",
            (args.dialogue,),
        )
        if not rows:
            raise NotFound("Dialogue is not available in this chronological view")
        body = rows[0]["text"]
        end = min(len(body), args.offset + args.limit)
        return dict(
            dialogue=args.dialogue,
            text=body[args.offset : end],
            next_offset=end if end < len(body) else None,
            total_characters=len(body),
        )

    for name, schema, handler, description in (
        (
            "source.search",
            Search,
            search,
            "Lexically search original observed turns. Choose keywords; optional dialogue filter. Returns turn references, previews and dialogue numbers; no model call.",
        ),
        (
            "source.read",
            Read,
            read,
            "Read an observed dialogue by its sequential number, with original turn references. Paginate using next_offset. Future/current-query dialogues are unavailable.",
        ),
    ):
        app.registry.register(
            ToolDefinition(
                name=name,
                description=description,
                input_model=schema,
                handler=handler,
                permissions=frozenset({"source:read"}),
                concurrency_safe=True,
                resource_access={"realmem_sources": "read"},
            )
        )


def schema(db):
    # execute individually: executescript would implicitly commit Store.tx.
    for sql in (
        "CREATE TABLE IF NOT EXISTS realmem_autonomy_meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS realmem_autonomy_events (ordinal INTEGER PRIMARY KEY,report TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS realmem_dialogues (number INTEGER PRIMARY KEY,text TEXT NOT NULL)",
        "CREATE VIRTUAL TABLE IF NOT EXISTS realmem_source_fts USING fts5(source_ref UNINDEXED,dialogue UNINDEXED,speaker UNINDEXED,content)",
    ):
        db.execute(sql)


def publish(db, event):
    if db.execute(
        "SELECT 1 FROM realmem_dialogues WHERE number=?", (event.session_index,)
    ).fetchone():
        return
    turns = event.payload["turns"]
    text = "\n\n".join(f"[{t['source_ref']}] {t['speaker']}: {t['content']}" for t in turns)
    db.execute("INSERT INTO realmem_dialogues VALUES (?,?)", (event.session_index, text))
    db.executemany(
        "INSERT INTO realmem_source_fts VALUES (?,?,?,?)",
        [(t["source_ref"], event.session_index, t["speaker"], t["content"]) for t in turns],
    )


async def snapshot(app, destination):
    """Back up committed state under the store lock, outside its write transaction."""

    def copy():
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".copying")
        with sqlite3.connect(app.settings.storage.database_path) as src:
            dst = sqlite3.connect(temporary)
            try:
                src.backup(dst)
            finally:
                dst.close()
        temporary.replace(destination)

    async with app.store.lock:
        await run_blocking(copy)


def remove_snapshot(directory):
    # Only exact generated filenames, after their runtime and readers close.
    for suffix in ("", "-wal", "-shm", ".runtime.lock"):
        target = (directory / ("state.sqlite3" + suffix)).resolve()
        if target.parent != directory.resolve():
            raise ValueError("Snapshot cleanup escaped its directory")
        target.unlink(missing_ok=True)


class AutonomousEpisode:
    def __init__(self, source, episode, condition, directory, provider_factory, *, identity=None):
        self.episode, self.condition, self.directory = episode, condition, Path(directory)
        self.settings = configured(source, condition, self.directory)
        self.provider_factory = provider_factory
        self.binding = dict(
            version=VERSION,
            episode=episode.digest,
            condition=condition,
            code=identity or code_hash(),
            settings=fingerprint(self.settings.model_dump(mode="json", exclude={"storage"})),
        )
        self.app = None

    def runtime(self, settings, event=None):
        app = AgentRuntime(settings, provider=self.provider_factory(settings, event))
        app.coordinator.closing = True
        register_sources(app)
        return app

    async def open(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        self.app = self.runtime(self.settings)
        await self.app.__aenter__()
        try:

            def initialize(db):
                schema(db)
                row = db.execute(
                    "SELECT value FROM realmem_autonomy_meta WHERE key='binding'"
                ).fetchone()
                if row and json.loads(row[0]) != self.binding:
                    raise ValueError(
                        "Resume binding differs: data, condition, code or configuration"
                    )
                if not row:
                    if db.execute("SELECT 1 FROM runs LIMIT 1").fetchone():
                        raise ValueError("Refuse unrelated runtime database")
                    db.execute(
                        "INSERT INTO realmem_autonomy_meta VALUES ('binding',?)",
                        (canonical(self.binding),),
                    )

            await self.app.store.tx(initialize)
            roots = await self.app.store.query("SELECT id FROM sessions WHERE parent_id IS NULL")
            self.root_id = (
                roots[0]["id"] if roots else (await self.app.create_session(ROOT_OBJECTIVE)).id
            )
            self.app.coordinator.closing = False
            await self.app.coordinator.dispatch()
            return self
        except BaseException:
            await self.app.close()
            raise

    async def close(self):
        if self.app:
            await self.app.close()

    async def completed(self):
        return [
            json.loads(r["report"])
            for r in await self.app.store.query(
                "SELECT report FROM realmem_autonomy_events ORDER BY ordinal"
            )
        ]

    async def process(self, event):
        records = await self.completed()
        if event.ordinal < len(records):
            return records[event.ordinal]
        if event.ordinal != len(records) or self.episode.events[event.ordinal] != event:
            raise ValueError("Events must follow their original temporal order")
        if any(r["kind"] == "observe" and not r["root_success"] for r in records):
            raise ValueError("Failed observation prevents trustworthy continuation")
        directory = self.directory / "events" / f"{event.ordinal:05d}"
        directory.mkdir(parents=True, exist_ok=True)
        report_file = directory / "report.json"
        if report_file.exists():
            report = json.loads(report_file.read_text(encoding="utf-8"))
            if report["input_hash"] != fingerprint(event.payload):
                raise ValueError("Event recovery input mismatch")
        else:
            start = time.monotonic()
            if event.kind == "observe":
                await self.app.store.tx(lambda db: publish(db, event))
                report = await self.execute(self.app, event, directory)
            else:
                branch_settings = self.settings.model_copy(deep=True)
                branch_settings.storage = StorageConfig(
                    database_path=directory / "state.sqlite3",
                    workspace_path=directory / "workspaces",
                    artifact_path=directory / "artifacts",
                )
                if not branch_settings.storage.database_path.exists():
                    await snapshot(self.app, branch_settings.storage.database_path)
                async with self.runtime(branch_settings, event) as branch:
                    meta = await branch.store.query(
                        "SELECT value FROM realmem_autonomy_meta WHERE key='binding'"
                    )
                    if json.loads(meta[0]["value"]) != self.binding:
                        raise ValueError("Query snapshot binding mismatch")
                    branch.coordinator.closing = False
                    await branch.coordinator.dispatch()
                    report = await self.execute(branch, event, directory)
            report["elapsed_seconds"] = time.monotonic() - start
            # A resumed partial event is explicitly excluded from speed claims.
            report["input_hash"] = fingerprint(event.payload)
            report = json.loads(canonical(report))
            write_json(report_file, report)
        await self.app.store.tx(
            lambda db: db.execute(
                "INSERT INTO realmem_autonomy_events VALUES (?,?)",
                (event.ordinal, canonical(report)),
            )
        )
        if event.kind == "query":
            await run_blocking(remove_snapshot, directory)
        return report

    async def execute(self, app, event, directory):
        if hasattr(app.provider, "sample_id"):
            app.provider.sample_id = (
                f"{self.episode.digest[:12]}/{self.condition}/{event.ordinal}/{event.kind}"
            )
        if event.kind == "observe":
            prompt = canonical(dict(event="observe", dialogue=event.session_index, **event.payload))
        else:
            prompt = canonical(dict(event="query", **event.payload))
        previous = await app.store.query(
            "SELECT result FROM idempotency WHERE scope=? AND key=?",
            ("host-send:" + self.root_id, f"realmem-event-{event.ordinal}"),
        )
        # app.send has its own durable key; the report additionally records whether
        # this invocation continued work, so interrupted timings cannot look faster.
        before = await app.store.query("SELECT COUNT(*) AS n FROM runs")
        run = await app.send(self.root_id, prompt, idempotency_key=f"realmem-event-{event.ordinal}")
        after = await app.store.query("SELECT COUNT(*) AS n FROM runs")
        resumed = bool(previous) or before[0]["n"] == after[0]["n"]
        outcome = await app.task_api.wait(run.id, timeout=app.settings.budget.timeout_seconds + 15)
        if not outcome["completed"]:
            await app.task_api.cancel(run.id)
            outcome = await app.task_api.wait(run.id, timeout=5)
        root = await app.store.run(run.id)
        answer, refs, output_error = None, [], None
        try:
            parsed = json.loads(root.result)
            if not isinstance(parsed, dict):
                raise ValueError("Final output must be an object")
            if event.kind == "query":
                answer = parsed.get("answer")
                refs = parsed.get("source_refs", [])
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError("Missing nonempty answer")
                if (
                    not isinstance(refs, list)
                    or len(refs) > 64
                    or any(not isinstance(r, str) for r in refs)
                ):
                    raise ValueError("Invalid source_refs")
                for ref in refs:
                    if not await app.store.query(
                        "SELECT 1 FROM realmem_source_fts WHERE source_ref=? LIMIT 1", (ref,)
                    ):
                        raise ValueError("Citation is not in the available historical view")
        except (ValueError, TypeError) as exc:
            output_error = str(exc)
        ids = [r["id"] for r in outcome["runs"]]
        placeholders = ",".join("?" for _ in ids)
        traces = await app.store.query(
            f"SELECT * FROM events WHERE run_id IN ({placeholders}) ORDER BY sequence", tuple(ids)
        )
        for row in traces:
            row["payload"] = json.loads(row["payload"])
        messages = await app.store.query(
            f"SELECT * FROM messages WHERE run_id IN ({placeholders}) ORDER BY position", tuple(ids)
        )
        calls = await app.store.query(
            f"SELECT * FROM tool_calls WHERE run_id IN ({placeholders}) ORDER BY rowid", tuple(ids)
        )
        sessions = await app.store.query(
            f"SELECT data FROM sessions WHERE id IN (SELECT session_id FROM runs WHERE id IN ({placeholders}))",
            tuple(ids),
        )
        session_records = [json.loads(r["data"]) for r in sessions]
        audit = dict(
            runs=outcome["runs"],
            messages=messages,
            tool_calls=calls,
            sessions=session_records,
            trace=traces,
        )
        write_json(directory / "audit.json", audit)
        analysis = analyze(
            traces, app.coordinator.limit, app.settings.runtime.max_concurrent_tool_calls
        )
        return dict(
            ordinal=event.ordinal,
            kind=event.kind,
            query_id=event.query_id,
            dialogue=event.session_index,
            condition=self.condition,
            root_run_id=run.id,
            root_success=root.status == "SUCCEEDED",
            all_runs_success=outcome["succeeded"],
            completed=outcome["completed"],
            output_valid=output_error is None,
            output_error=output_error,
            raw_output=root.result,
            answer=answer,
            source_refs=refs,
            resumed_event=resumed,
            usage=outcome["usage"],
            run_errors=[r["error"] for r in outcome["runs"] if r.get("error")],
            delegated_runs=len(ids) - 1,
            native_delegation_calls=sum(
                c["name"].replace("_", ".", 1)
                in {"session.delegate", "session.spawn", "session.spawn_batch", "session.send"}
                for c in calls
            ),
            reuse_calls=sum(c["name"] in {"session.send", "session_send"} for c in calls),
            continued_existing_sessions=sum(
                s["id"] != self.root_id and s["created_at"] < root.created_at
                for s in session_records
            ),
            analysis=analysis,
        )
