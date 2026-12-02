"""Application lifecycle and the single universal agent loop used by every session."""

import asyncio
import json
import logging
import os
import time
from pathlib import Path

from lsr.async_utils import drain
from lsr.budget import enforce_ancestry, remaining, settle
from lsr.config import Settings
from lsr.context import ContextBuilder, estimate
from lsr.coordinator import Coordinator
from lsr.errors import (
    BudgetExceeded,
    Conflict,
    InvalidOutput,
    PermissionDenied,
    UncertainSideEffect,
)
from lsr.events import EventBus
from lsr.models import (
    TERMINAL,
    Agent,
    IncomingMessage,
    LLMResponse,
    OutgoingMessage,
    Run,
    RunStatus,
    Session,
    SessionStatus,
    now,
    uid,
)
from lsr.output import json_object
from lsr.providers import LLMProvider
from lsr.providers.mock import MockProvider
from lsr.providers.openai_compatible import OpenAICompatibleProvider, tool_message
from lsr.rpc import RPC, cached, remember
from lsr.skills import SkillLoader
from lsr.storage import (
    Store,
    dumps,
    event,
    get_run,
    get_session,
    message,
    save_run,
    save_session,
    transition,
)
from lsr.storage import (
    checkpoint as save_checkpoint,
)
from lsr.tools.registry import SideEffect, ToolContext, ToolRegistry
from lsr.tools.workspace import Workspace


class DatabaseLease:
    """OS file lock: refuse multiple live runtime processes for one SQLite database."""

    def __init__(self, path: Path):
        self.path = Path(str(path.resolve()) + ".runtime.lock")
        self.stream = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stream = self.path.open("a+b")
        try:
            stream.seek(0)
            if os.name == "nt":
                import msvcrt

                if self.path.stat().st_size == 0:
                    stream.write(b"0")
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            stream.close()
            raise Conflict("Another runtime already owns this database") from exc
        self.stream = stream

    def release(self):
        if self.stream:
            self.stream.close()
            self.stream = None


class AgentRuntime:
    def __init__(self, config: Settings | None = None, *, provider: LLMProvider | None = None):
        self.settings = config or Settings()
        self.features = self.settings.resolved_features()
        self.provider = provider
        self.store = Store(self.settings.storage.database_path)
        self.lease = DatabaseLease(self.settings.storage.database_path)
        self.skills = SkillLoader(self.settings.skills.directory)
        self.registry = ToolRegistry(self.settings.runtime.max_concurrent_tool_calls)
        self.registry.parallel = self.features.parallel_tool_calls
        self.registry.control_capacity = asyncio.Semaphore(
            self.settings.runtime.max_concurrent_control_calls
        )
        self.registry.observer = self.observe_tool
        if not self.features.batch_spawn:
            self.registry.disabled.add("session.spawn_batch")
        if not self.features.compact_delegation or not self.features.batch_spawn:
            self.registry.disabled.add("session.delegate")
        if not self.features.delegation:
            self.registry.disabled.update(
                {"session.spawn", "session.spawn_batch", "session.delegate", "session.send"}
            )
        self.workspace = Workspace(
            self.settings.storage.workspace_path, self.settings.runtime.max_file_bytes
        )
        self.events = EventBus(self.store)
        self.coordinator = Coordinator(self)
        self.rpc = RPC(self)
        self.rpc.register()
        self.context = ContextBuilder(self)
        self.agent: Agent | None = None
        self.accepting = False
        self.log_task: asyncio.Task | None = None
        self.close_task: asyncio.Task | None = None
        from lsr.headless import TaskAPI

        self.task_api = TaskAPI(self)

    async def observe_tool(self, kind, ctx, tool):
        def record(db):
            run = get_run(db, ctx.run_id)
            event(
                db,
                get_session(db, run.session_id),
                kind,
                run,
                {
                    "tool_call_id": ctx.call_id,
                    "tool_name": tool.name,
                    "resource_class": "control" if tool.control_plane else "io",
                },
            )

        await self.store.tx(record)

    async def __aenter__(self):
        if self.accepting or self.close_task is not None:
            raise Conflict("A runtime instance has one application lifecycle")
        self.lease.acquire()
        try:
            await self.store.open()
            cursor = await self.store.query("SELECT COALESCE(MAX(sequence),0) AS n FROM events")
            self.events.logged_sequence = cursor[0]["n"]
            if self.provider is None:
                self.provider = (
                    MockProvider()
                    if self.settings.llm.provider == "mock"
                    else (OpenAICompatibleProvider(self.settings.llm))
                )
            from lsr.providers.gateway import LLMGateway

            self.gateway = LLMGateway(self)
            if isinstance(self.provider, OpenAICompatibleProvider):
                self.provider.admit_attempt = self.gateway.admit_retry
                self.provider.release_attempt = self.gateway.release_attempt
            logging.getLogger("lsr.events").setLevel(self.settings.logging.level)
            rows = await self.store.query("SELECT data FROM agents ORDER BY rowid LIMIT 1")
            if rows:
                self.agent = Agent.model_validate_json(rows[0]["data"])
            else:
                self.agent = Agent(
                    name=self.settings.agent.name,
                    instructions=self.settings.agent.instructions,
                    default_model=self.settings.llm.model,
                    default_tool_permissions=self.settings.agent.default_tool_permissions,
                    default_skills=self.settings.agent.default_skills,
                    memory_namespace=self.settings.agent.memory_namespace,
                    policy=self.settings.agent.policy,
                )
                await self.store.tx(
                    lambda db: db.execute(
                        "INSERT INTO agents VALUES (?,?)",
                        (self.agent.id, self.agent.model_dump_json()),
                    )
                )
            self.accepting = True
            self.log_task = asyncio.create_task(self.events.log_events(), name="lsr-event-logger")
            await self.recover()
            await self.coordinator.dispatch()
            return self
        except BaseException:
            await self.close()
            raise

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()

    async def close(self) -> None:
        self.accepting = False
        if self.close_task is None:
            self.close_task = asyncio.create_task(self.close_resources(), name="lsr-shutdown")
        try:
            await asyncio.shield(self.close_task)
        except asyncio.CancelledError:
            await drain(self.close_task)
            raise

    async def close_resources(self) -> None:
        try:
            await self.coordinator.close()
        finally:
            self.events.closed = True
            self.events.notify()
            try:
                if self.log_task:
                    await self.log_task
                if self.store.connection is not None:
                    await self.events.flush_logs()
            finally:
                try:
                    if self.provider:
                        await self.provider.close()
                finally:
                    try:
                        await self.store.close()
                    finally:
                        self.lease.release()

    def authorize_session(self, caller: Session, target: Session):
        if caller.agent_id != target.agent_id:
            raise PermissionDenied("Cross-agent session access denied")
        if caller.allowed_session_ids is not None and target.id not in {
            caller.id,
            *caller.allowed_session_ids,
        }:
            raise PermissionDenied("Session is outside caller's authorized scope")

    async def create_session(
        self,
        objective: str,
        *,
        title: str | None = None,
        kind: str = "root",
        permissions: set[str] | None = None,
        agent: Agent | None = None,
        **fields,
    ) -> Session:
        """Trusted host API. Model-created sessions must use session.spawn instead."""
        if not self.accepting:
            raise Conflict("Runtime is not accepting work")
        identity = agent or self.agent
        fields.setdefault("enabled_skills", identity.default_skills)
        session = Session(
            agent_id=identity.id,
            title=title or objective[:100],
            objective=objective,
            kind=kind,
            budget=self.settings.budget,
            tool_permissions=permissions
            if permissions is not None
            else identity.default_tool_permissions,
            **fields,
        )
        await self.store.tx(lambda db: self.rpc.insert_session(db, session))
        self.coordinator.notify()
        return session

    async def send(
        self,
        session_id: str,
        content: str,
        *,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> Run:
        """Trusted channel submission; models cannot invoke this method directly."""
        if not self.accepting:
            raise Conflict("Runtime is not accepting work")

        def submit(db):
            previous = cached(db, "host-send:" + session_id, idempotency_key)
            if previous:
                return get_run(db, previous["run_id"])
            session = get_session(db, session_id)
            run, _ = self.rpc.insert_run(db, session, content, correlation_id=correlation_id)
            remember(db, "host-send:" + session_id, idempotency_key, {"run_id": run.id})
            return run

        run = await self.store.tx(submit)
        await self.coordinator.dispatch()
        self.coordinator.notify()
        return run

    async def receive(self, incoming: IncomingMessage) -> Run:
        """Persist an input and choose an idle main or an independent control execution scope."""
        if not self.accepting:
            raise Conflict("Runtime is not accepting work")
        if incoming.agent_id and incoming.agent_id != self.agent.id:
            raise PermissionDenied("Channel agent mismatch")

        def existing(db):
            row = db.execute(
                "SELECT run_id FROM pending_inputs WHERE id=?", (incoming.id,)
            ).fetchone()
            return get_run(db, row["run_id"]) if row and row["run_id"] else None

        prior = await self.store.tx(existing)
        if prior:
            return prior

        # All input acceptance is serialized by this transaction, including main-session selection.
        def submit(db):
            prior = existing(db)
            if prior:
                return prior
            sessions = [
                Session.model_validate_json(row["data"])
                for row in db.execute(
                    "SELECT data FROM sessions WHERE agent_id=? AND status='ACTIVE'",
                    (self.agent.id,),
                )
            ]
            main = next(
                (
                    session
                    for session in sessions
                    if session.kind == "main"
                    and session.context.get("conversation_id", "default")
                    == incoming.conversation_id
                    and session.context.get("channel_id", "cli") == incoming.channel_id
                ),
                None,
            )
            if main is None:
                main = Session(
                    agent_id=self.agent.id,
                    kind="main",
                    title="Main session",
                    objective="Help the user and coordinate ongoing work",
                    budget=self.settings.budget,
                    tool_permissions=self.agent.default_tool_permissions,
                    enabled_skills=self.agent.default_skills,
                    context={
                        "channel_id": incoming.channel_id,
                        "conversation_id": incoming.conversation_id,
                    },
                )
                self.rpc.insert_session(db, main)
            busy = db.execute(
                "SELECT 1 FROM runs WHERE session_id=? AND status NOT IN "
                "('SUCCEEDED','FAILED','CANCELLED')",
                (main.id,),
            ).fetchone()
            target = main
            if busy:
                descriptors = []
                for session in sorted(sessions, key=lambda item: item.last_active_at, reverse=True)[
                    :12
                ]:
                    active = db.execute(
                        "SELECT id,status FROM runs WHERE session_id=? AND status NOT IN "
                        "('SUCCEEDED','FAILED','CANCELLED') ORDER BY rowid LIMIT 1",
                        (session.id,),
                    ).fetchone()
                    descriptors.append(
                        {
                            "session_id": session.id,
                            "title": session.title,
                            "objective": session.objective[:500],
                            "kind": session.kind,
                            "active_run": dict(active) if active else None,
                        }
                    )
                interactions = []
                for row in db.execute(
                    "SELECT data,session_id,run_id FROM pending_inputs WHERE agent_id=? "
                    "ORDER BY rowid DESC LIMIT 12",
                    (self.agent.id,),
                ):
                    previous = IncomingMessage.model_validate_json(row["data"])
                    if (previous.channel_id, previous.conversation_id) == (
                        incoming.channel_id,
                        incoming.conversation_id,
                    ):
                        interactions.append(
                            {
                                "request_id": previous.id,
                                "session_id": row["session_id"],
                                "run_id": row["run_id"],
                                "content_preview": previous.content[:1000],
                            }
                        )
                target = Session(
                    agent_id=self.agent.id,
                    kind="control",
                    title="Interactive input",
                    objective="Respond to new input while other work runs. Discover session descriptors "
                    "when useful; use RPC to coordinate, query progress or send corrections.",
                    budget=self.settings.budget,
                    tool_permissions=self.agent.default_tool_permissions,
                    enabled_skills=self.agent.default_skills,
                    context={
                        "channel_id": incoming.channel_id,
                        "conversation_id": incoming.conversation_id,
                        "session_descriptors": descriptors,
                        "recent_interactions": interactions,
                        "reply_to": incoming.reply_to,
                    },
                )
                self.rpc.insert_session(db, target)
            run, _ = self.rpc.insert_run(db, target, incoming.content, correlation_id=incoming.id)
            db.execute(
                "INSERT INTO pending_inputs VALUES (?,?,?,?,?)",
                (incoming.id, self.agent.id, target.id, run.id, incoming.model_dump_json()),
            )
            return run

        run = await self.store.tx(submit)
        await self.coordinator.dispatch()
        self.coordinator.notify()
        return run

    async def wait(
        self, run_ids: list[str], mode: str = "all", timeout: float | None = None
    ) -> dict:
        return await self.coordinator.wait(run_ids, mode, timeout)

    async def finish(
        self,
        run_id: str,
        status: RunStatus,
        *,
        result: str = "",
        error: dict | None = None,
        final_message: dict | None = None,
    ):
        await self.store.tx(
            lambda db: self.finish_in_transaction(
                db, run_id, status, result=result, error=error, final_message=final_message
            )
        )
        self.coordinator.clear_deadline(run_id)
        self.coordinator.notify()

    def finish_in_transaction(
        self,
        db,
        run_id: str,
        status: RunStatus,
        *,
        result: str = "",
        error: dict | None = None,
        final_message: dict | None = None,
    ) -> None:
        """Commit output, state, outbox and resource settlement together with caller's work."""
        run = get_run(db, run_id)
        if run.status in TERMINAL:
            return
        if status == RunStatus.FAILED and run.status in {
            RunStatus.SUSPENDED,
            RunStatus.INTERRUPTED,
        }:
            return
        if status == RunStatus.SUCCEEDED:
            pending = db.execute(
                "SELECT 1 FROM tool_calls WHERE run_id=? AND (status!='COMPLETED' "
                "OR NOT EXISTS(SELECT 1 FROM messages WHERE id=('tool:' || tool_calls.id)))",
                (run_id,),
            ).fetchone()
            if (
                pending
                or db.execute("SELECT 1 FROM wait_conditions WHERE run_id=?", (run_id,)).fetchone()
            ):
                raise Conflict("Cannot complete a run with unresolved tools or waits")
        run.result, run.error = result, error
        run.child_runs = []
        for row in db.execute(
            "SELECT child_run_id FROM budget_reservations WHERE parent_run_id=?", (run_id,)
        ):
            child = get_run(db, row["child_run_id"])
            run.child_runs.append(
                {
                    "run_id": child.id,
                    "session_id": child.session_id,
                    "status": child.status,
                    "artifact_refs": child.result_artifact_ids,
                }
            )
        reservation = db.execute(
            "SELECT * FROM llm_reservations WHERE run_id=?", (run_id,)
        ).fetchone()
        if reservation:
            run.usage.input_tokens += reservation["input_tokens"]
            run.usage.output_tokens += reservation["output_tokens"]
            run.usage.total_tokens += reservation["input_tokens"] + reservation["output_tokens"]
            run.usage.estimated = True
            db.execute("DELETE FROM llm_reservations WHERE run_id=?", (run_id,))
        if final_message:
            message(db, run.session_id, run.id, "assistant", final_message)
        session = get_session(db, run.session_id)
        if error and error.get("code") == "budget_exhausted":
            event(db, session, "budget.exhausted", run)
        transition(db, run, status)
        if (
            session.status == SessionStatus.SUSPENDED
            and not db.execute(
                "SELECT 1 FROM runs WHERE session_id=? AND status IN ('SUSPENDED','INTERRUPTED')",
                (session.id,),
            ).fetchone()
        ):
            session.status = SessionStatus.ACTIVE
            save_session(db, session)
        if db.execute("SELECT 1 FROM pending_inputs WHERE run_id=?", (run.id,)).fetchone():
            output = OutgoingMessage(
                correlation_id=run.correlation_id,
                agent_id=session.agent_id,
                session_id=run.session_id,
                run_id=run.id,
                content=result or str(error or status),
                status=status,
                child_runs=run.child_runs,
                artifact_refs=run.result_artifact_ids,
            )
            db.execute(
                "INSERT OR IGNORE INTO channel_outputs(run_id,data) VALUES (?,?)",
                (run.id, output.model_dump_json()),
            )
        db.execute("DELETE FROM wait_conditions WHERE run_id=?", (run_id,))
        settle(db, run_id)

    async def checkpoint(self, run_id: str) -> bool:
        def checkpoint(db):
            run = get_run(db, run_id)
            if run.status in TERMINAL:
                return True
            session = get_session(db, run.session_id)
            save_checkpoint(db, run_id)
            run = get_run(db, run_id)
            if run.suspend_requested:
                transition(db, run, RunStatus.SUSPENDED)
                session.status = SessionStatus.SUSPENDED
                save_session(db, session)
                return True
            return False

        return await self.store.tx(checkpoint)

    async def execute(self, run_id: str):
        while True:
            run = await self.store.run(run_id)
            if run.status in TERMINAL or run.status in {RunStatus.SUSPENDED, RunStatus.INTERRUPTED}:
                return
            # Replay persisted observable work before making another model request.
            calls = await self.store.query(
                "SELECT * FROM tool_calls WHERE run_id=? AND NOT EXISTS "
                "(SELECT 1 FROM messages WHERE id=('tool:' || tool_calls.id)) ORDER BY rowid",
                (run_id,),
            )
            if calls:
                await self.execute_batch(run_id, calls)
                if await self.checkpoint(run_id):
                    return
                continue
            if await self.checkpoint(run_id):
                return

            await self.coordinator.yield_capacity(run_id)

            def allowance(db):
                current = get_run(db, run_id)
                enforce_ancestry(db, current)
                available = remaining(db, current)
                if available["steps"] <= 0 or available["llm_calls"] <= 0:
                    raise BudgetExceeded("Step or LLM call budget exhausted")
                maximum = min(
                    self.settings.runtime.output_tokens,
                    available["output_tokens"],
                    available["total_tokens"],
                )
                if maximum <= 0 or available["input_tokens"] <= 0:
                    raise BudgetExceeded("Token budget exhausted")
                return maximum, available

            maximum, available = await self.store.tx(allowance)
            request = await self.context.build(await self.store.run(run_id), maximum)
            predicted_input = estimate([request.messages, request.tools])
            maximum = min(maximum, available["total_tokens"] - predicted_input)
            if predicted_input > available["input_tokens"] or maximum <= 0:
                raise BudgetExceeded("Estimated request exceeds remaining token allocation")
            request.max_output_tokens = maximum

            def before_request(
                db, predicted_input=predicted_input, maximum=maximum, request=request
            ):
                current = get_run(db, run_id)
                enforce_ancestry(db, current)
                if current.status != RunStatus.RUNNING or now() >= current.deadline_at:
                    raise Conflict("Run stopped before provider admission")
                current_remaining = remaining(db, current)
                if current_remaining["steps"] <= 0 or current_remaining["llm_calls"] <= 0:
                    raise BudgetExceeded("Run budget exhausted before provider admission")
                current.usage.steps += 1
                current.usage.llm_calls += 1
                save_run(db, current)
                db.execute(
                    "INSERT INTO llm_reservations VALUES (?,?,?)",
                    (run_id, predicted_input, maximum),
                )
                event(
                    db,
                    get_session(db, current.session_id),
                    "llm.request.started",
                    current,
                    {
                        "estimated_input_tokens": predicted_input,
                        "reserved_output_tokens": maximum,
                        "capacity_queue_duration": request.metadata.get(
                            "capacity_queue_duration", 0
                        ),
                    },
                )

            started = time.monotonic()
            try:
                response = await self.gateway.generate(request, predicted_input, before_request)
            except Exception:
                await self.store.tx(
                    lambda db, run=run, started=started: event(
                        db,
                        get_session(db, run.session_id),
                        "llm.request.failed",
                        get_run(db, run_id),
                        {"duration": time.monotonic() - started},
                    )
                )
                raise
            await self.persist_response(
                run_id, response, predicted_input, request.metadata["transport_duration"]
            )
            if not response.tool_calls:
                return

    async def persist_response(
        self, run_id: str, response: LLMResponse, predicted_input: int, duration: float
    ):
        def persist(db):
            run = get_run(db, run_id)
            if run.status != RunStatus.RUNNING:
                raise Conflict("Run no longer owns execution")
            session = get_session(db, run.session_id)
            usage = response.usage
            if usage is None:
                from lsr.models import Usage

                output = estimate(response.model_dump())
                usage = Usage(
                    input_tokens=predicted_input,
                    output_tokens=output,
                    total_tokens=predicted_input + output,
                    estimated=True,
                )
            for field in ["input_tokens", "output_tokens", "total_tokens", "cached_tokens"]:
                amount = (
                    max(usage.total_tokens, usage.input_tokens + usage.output_tokens)
                    if field == "total_tokens"
                    else getattr(usage, field)
                )
                setattr(run.usage, field, getattr(run.usage, field) + amount)
            run.usage.estimated = run.usage.estimated or usage.estimated
            save_run(db, run)
            db.execute("DELETE FROM llm_reservations WHERE run_id=?", (run_id,))
            event(
                db,
                session,
                "llm.request.completed",
                run,
                {
                    "duration": duration,
                    "input_tokens": usage.input_tokens,
                    "output_tokens": usage.output_tokens,
                    "estimated": usage.estimated,
                    "cached_tokens": usage.cached_tokens,
                },
            )
            if any(value < 0 for value in remaining(db, run).values()):
                # Persist actual accounting even when the provider exceeded our estimate/cap.
                return BudgetExceeded("Provider-reported usage exceeded the run allocation")
            if response.tool_calls:
                if response.finish_reason not in {
                    "stop",
                    "tool_calls",
                    "function_call",
                    "end_turn",
                }:
                    event(
                        db,
                        session,
                        "llm.response.incomplete",
                        run,
                        {
                            "finish_reason": response.finish_reason,
                            "tool_calls_rejected": len(response.tool_calls),
                        },
                    )
                    return Conflict("Provider response ended before the tool batch was complete")
                ids = [call.id for call in response.tool_calls]
                if len(ids) != len(set(ids)) or any(
                    db.execute(
                        "SELECT 1 FROM tool_calls WHERE run_id=? AND call_id=?", (run_id, cid)
                    ).fetchone()
                    for cid in ids
                ):
                    return Conflict("Provider returned duplicate tool-call IDs")
                message(
                    db,
                    session.id,
                    run_id,
                    "assistant",
                    {
                        "role": "assistant",
                        "content": response.content or None,
                        "tool_calls": [tool_message(call) for call in response.tool_calls],
                    },
                )
                for call in response.tool_calls:
                    try:
                        effect = self.registry.get(call.name).side_effect
                    except Exception:
                        effect = SideEffect.READ_ONLY
                    db.execute(
                        "INSERT INTO tool_calls(id,run_id,call_id,name,arguments,status,side_effect) "
                        "VALUES (?,?,?,?,?,'PENDING',?)",
                        (uid(), run_id, call.id, call.name, dumps(call.arguments), effect),
                    )
            else:
                if response.finish_reason not in {"stop", "end_turn"}:
                    return Conflict("Provider response ended without a complete final answer")
                content = response.content
                if self.settings.runtime.final_output_format == "json_object":
                    try:
                        content = json_object(content)
                    except InvalidOutput as exc:
                        message(
                            db,
                            session.id,
                            run_id,
                            "assistant",
                            {"role": "assistant", "content": response.content},
                        )
                        event(db, session, "output.invalid", run, {"format": "json_object"})
                        return exc
                    event(
                        db,
                        session,
                        "output.validated",
                        run,
                        {"format": "json_object", "normalized": content != response.content},
                    )
                self.finish_in_transaction(
                    db,
                    run_id,
                    RunStatus.SUCCEEDED,
                    result=content,
                    final_message={"role": "assistant", "content": response.content},
                )
            return None

        problem = await self.store.tx(persist)
        if problem:
            raise problem
        if not response.tool_calls:
            self.coordinator.clear_deadline(run_id)
        self.coordinator.notify()

    async def execute_batch(self, run_id: str, calls: list[dict]):
        # Consecutive explicitly safe reads can overlap. Writes and unknown tools serialize.
        index = 0
        while index < len(calls):
            if (await self.store.run(run_id)).status in TERMINAL:
                return
            group = []
            has_wait = False
            while index < len(calls):
                call = calls[index]
                try:
                    tool = self.registry.get(call["name"])
                    safe = self.features.parallel_tool_calls and (
                        tool.concurrency_safe or tool.releases_capacity
                    )
                    if tool.releases_capacity:
                        if has_wait:
                            break
                        has_wait = True
                except Exception:
                    safe = False
                if not safe:
                    if not group:
                        group.append(call)
                        index += 1
                    break
                group.append(call)
                index += 1
            if len(group) == 1:
                await self.execute_call(run_id, group[0])
            else:
                # TaskGroup cancels siblings before leaving on an unexpected execution failure.
                async with asyncio.TaskGroup() as tasks:
                    for call in group:
                        tasks.create_task(self.execute_call(run_id, call))

        if not self.features.eager_dispatch:
            await self.coordinator.dispatch()

        # Stable provider message order, independent of completion order.
        def commit_results(db):
            run = get_run(db, run_id)
            for call in calls:
                row = db.execute("SELECT * FROM tool_calls WHERE id=?", (call["id"],)).fetchone()
                if row["status"] != "COMPLETED":
                    raise UncertainSideEffect("Tool batch contains unresolved execution")
                message(
                    db,
                    run.session_id,
                    run_id,
                    "tool",
                    {"role": "tool", "tool_call_id": row["call_id"], "content": row["result"]},
                    "tool:" + row["id"],
                )

        await self.store.tx(commit_results)

    async def execute_call(self, run_id: str, call: dict):
        started = time.monotonic()

        def begin(db):
            row = db.execute("SELECT * FROM tool_calls WHERE id=?", (call["id"],)).fetchone()
            if row["status"] == "COMPLETED":
                return None
            if row["status"] == "UNKNOWN":
                raise UncertainSideEffect("Resolve unknown tool side effect before replay")
            run = get_run(db, run_id)
            if run.status not in {RunStatus.RUNNING, RunStatus.WAITING}:
                raise Conflict("Run has stopped")
            enforce_ancestry(db, run)
            available = remaining(db, run)
            saved_wait = db.execute(
                "SELECT data FROM wait_conditions WHERE run_id=?", (run_id,)
            ).fetchone()
            saved_wait = json.loads(saved_wait["data"]) if saved_wait else {}
            known_wait = (
                saved_wait.get("status") == "COMPLETED"
                and saved_wait.get("tool_record_id") == call["id"]
            )
            if not known_wait and available["tool_calls"] <= 0:
                raise BudgetExceeded("Tool-call budget exhausted")
            if not known_wait:
                run.usage.tool_calls += 1
            save_run(db, run)
            db.execute(
                "UPDATE tool_calls SET status='RUNNING',started_at=? WHERE id=?",
                (now(), call["id"]),
            )
            session = get_session(db, run.session_id)
            event(
                db,
                session,
                "tool.call.started",
                run,
                {"tool_name": call["name"], "tool_call_id": call["call_id"]},
            )
            return ToolContext(
                session.agent_id,
                session.id,
                run_id,
                call["id"],
                frozenset(session.tool_permissions),
                run.correlation_id,
                enforce_active=True,
                workspace_id=session.workspace_id,
            )

        ctx = await self.store.tx(begin)
        if ctx is None:
            return
        self.coordinator.notify()
        try:
            result = await self.registry.execute(call["name"], json.loads(call["arguments"]), ctx)
        except asyncio.CancelledError:

            def interrupted(db):
                if call["side_effect"] == SideEffect.NON_IDEMPOTENT_WRITE:
                    db.execute(
                        "UPDATE tool_calls SET status='UNKNOWN' WHERE id=? AND status='RUNNING'",
                        (call["id"],),
                    )

            await self.store.tx(interrupted)
            raise
        uncertain = (
            call["side_effect"] == SideEffect.NON_IDEMPOTENT_WRITE
            and not result["ok"]
            and result["error"]["code"] in {"tool_timeout", "tool_execution_error"}
        )

        def complete(db):
            db.execute(
                "UPDATE tool_calls SET status='COMPLETED',result=?,finished_at=? WHERE id=?",
                (dumps(result), now(), call["id"]),
            )
            # A completed wait snapshot survives until its Tool Result is committed.
            condition = db.execute(
                "SELECT data FROM wait_conditions WHERE run_id=?", (run_id,)
            ).fetchone()
            if condition and json.loads(condition["data"]).get("tool_record_id") == call["id"]:
                db.execute("DELETE FROM wait_conditions WHERE run_id=?", (run_id,))
            run = get_run(db, run_id)
            if uncertain:
                db.execute("UPDATE tool_calls SET status='UNKNOWN' WHERE id=?", (call["id"],))
                run.error = {
                    "code": "uncertain_side_effect",
                    "message": "Operator confirmation required",
                }
                if run.status in {RunStatus.RUNNING, RunStatus.WAITING}:
                    transition(db, run, RunStatus.SUSPENDED)
                    session = get_session(db, run.session_id)
                    session.status = SessionStatus.SUSPENDED
                    save_session(db, session)
            event(
                db,
                get_session(db, run.session_id),
                "tool.call.completed" if result["ok"] else "tool.call.failed",
                run,
                {
                    "tool_name": call["name"],
                    "duration": time.monotonic() - started,
                    "tool_call_id": call["call_id"],
                    "ok": result["ok"],
                },
            )

        await self.store.tx(complete)
        self.coordinator.notify()
        if uncertain:
            raise UncertainSideEffect("Tool outcome requires operator confirmation")

    async def recover(self):
        def recover(db):
            # Backfill new metadata from V1 funding edges without changing allocations.
            for row in db.execute(
                "SELECT child_run_id,parent_run_id FROM budget_reservations"
            ).fetchall():
                child = get_run(db, row["child_run_id"])
                if child.parent_run_id is None:
                    child.parent_run_id = row["parent_run_id"]
                    save_run(db, child)
            # V1 tool arguments are durable, so old spawn keys can gain a content
            # fingerprint and safely replay persisted children after an upgrade.
            from lsr.rpc.schemas import Spawn

            for row in db.execute(
                "SELECT t.*,r.session_id FROM tool_calls t JOIN runs r ON r.id=t.run_id WHERE t.name IN ('session_spawn','session.spawn')"
            ).fetchall():
                try:
                    raw = json.loads(row["arguments"])
                    raw = json.loads(raw) if isinstance(raw, str) else raw
                    args = Spawn.model_validate(raw)
                except ValueError:
                    continue
                scope, key = "spawn:" + row["session_id"], args.idempotency_key or row["id"]
                previous = cached(db, scope, key)
                if previous and "fingerprint" not in previous:
                    db.execute(
                        "UPDATE idempotency SET result=? WHERE scope=? AND key=?",
                        (
                            dumps({"fingerprint": self.rpc.fingerprint(args), "result": previous}),
                            scope,
                            key,
                        ),
                    )
            rows = db.execute(
                "SELECT data FROM runs WHERE status NOT IN "
                "('SUCCEEDED','FAILED','CANCELLED') ORDER BY rowid"
            ).fetchall()
            for row in rows:
                run = Run.model_validate_json(row["data"])
                session = get_session(db, run.session_id)
                if run.checkpoint_id:
                    saved = db.execute(
                        "SELECT data FROM checkpoints WHERE id=? AND run_id=?",
                        (run.checkpoint_id, run.id),
                    ).fetchone()
                    if not saved:
                        raise Conflict("Run references a missing checkpoint")
                    snapshot = json.loads(saved["data"])
                    if snapshot["session_id"] != run.session_id:
                        raise Conflict("Checkpoint belongs to a different session")
                    event(
                        db,
                        session,
                        "checkpoint.restored",
                        run,
                        {
                            "checkpoint_id": run.checkpoint_id,
                            "context_revision": snapshot["context_revision"],
                        },
                    )
                reservation = db.execute(
                    "SELECT * FROM llm_reservations WHERE run_id=?", (run.id,)
                ).fetchone()
                if reservation:
                    # Billing is unknown after a lost response. Conservatively consume the
                    # estimate plus output cap; never silently grant a fresh token allocation.
                    run.usage.input_tokens += reservation["input_tokens"]
                    run.usage.output_tokens += reservation["output_tokens"]
                    run.usage.total_tokens += (
                        reservation["input_tokens"] + reservation["output_tokens"]
                    )
                    run.usage.estimated = True
                    save_run(db, run)
                    db.execute("DELETE FROM llm_reservations WHERE run_id=?", (run.id,))
                if run.status == RunStatus.RUNNING:
                    transition(db, run, RunStatus.INTERRUPTED)
                unknown = False
                for tool in db.execute(
                    "SELECT * FROM tool_calls WHERE run_id=? AND status='RUNNING'", (run.id,)
                ).fetchall():
                    if tool["side_effect"] == SideEffect.NON_IDEMPOTENT_WRITE:
                        db.execute(
                            "UPDATE tool_calls SET status='UNKNOWN' WHERE id=?", (tool["id"],)
                        )
                        unknown = True
                    else:
                        db.execute(
                            "UPDATE tool_calls SET status='PENDING' WHERE id=?", (tool["id"],)
                        )
                unknown = unknown or bool(
                    db.execute(
                        "SELECT 1 FROM tool_calls WHERE run_id=? AND status='UNKNOWN'", (run.id,)
                    ).fetchone()
                )
                if unknown:
                    if run.status in {RunStatus.QUEUED, RunStatus.WAITING, RunStatus.INTERRUPTED}:
                        run.error = {
                            "code": "uncertain_side_effect",
                            "message": "Manual resolution required",
                        }
                        transition(db, run, RunStatus.SUSPENDED)
                        session.status = SessionStatus.SUSPENDED
                        save_session(db, session)
                elif run.status == RunStatus.INTERRUPTED:
                    transition(db, run, RunStatus.QUEUED)
                event(db, session, "recovery.checked", run, {"requires_confirmation": unknown})
            for row in db.execute(
                "SELECT id FROM runs WHERE status IN ('SUCCEEDED','FAILED','CANCELLED')"
            ):
                settle(db, row["id"])
            for row in db.execute("SELECT data FROM sessions WHERE status='SUSPENDED'").fetchall():
                session = Session.model_validate_json(row["data"])
                if not db.execute(
                    "SELECT 1 FROM runs WHERE session_id=? AND status IN ('SUSPENDED','INTERRUPTED')",
                    (session.id,),
                ).fetchone():
                    session.status = SessionStatus.ACTIVE
                    save_session(db, session)

        await self.store.tx(recover)
        self.coordinator.notify()

    async def resolve_tool(self, tool_record_id: str, *, confirmed_result: dict):
        """Trusted operator API only. Confirm an external outcome; never exposed to the LLM."""

        def resolve(db):
            row = db.execute("SELECT * FROM tool_calls WHERE id=?", (tool_record_id,)).fetchone()
            if not row or row["status"] != "UNKNOWN":
                raise Conflict("Tool is not awaiting confirmation")
            db.execute(
                "UPDATE tool_calls SET status='COMPLETED',result=?,finished_at=? WHERE id=?",
                (dumps({"ok": True, "data": confirmed_result}), now(), tool_record_id),
            )
            run = get_run(db, row["run_id"])
            event(
                db,
                get_session(db, run.session_id),
                "tool.call.resolved",
                run,
                {"tool_name": row["name"], "operator_confirmed": True},
            )

        await self.store.tx(resolve)

    async def pending_outputs(self) -> list[OutgoingMessage]:
        rows = await self.store.query(
            "SELECT data FROM channel_outputs WHERE delivered_at IS NULL ORDER BY rowid"
        )
        return [OutgoingMessage.model_validate_json(row["data"]) for row in rows]

    async def acknowledge_output(self, run_id: str):
        await self.store.tx(
            lambda db: db.execute(
                "UPDATE channel_outputs SET delivered_at=? WHERE run_id=?", (now(), run_id)
            )
        )
