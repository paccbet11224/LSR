"""Single-process admission, per-session ownership, and event-driven wait continuations."""

import asyncio
import json
import math
from typing import TYPE_CHECKING

from lsr.budget import remaining, settle
from lsr.dependencies import readiness, validate_graph
from lsr.errors import BudgetExceeded, Conflict, Deadlock, PermissionDenied
from lsr.models import TERMINAL, Run, RunStatus, SessionStatus, now
from lsr.storage import (
    checkpoint,
    elapsed_event,
    event,
    get_run,
    get_session,
    save_run,
    save_session,
    transition,
)

if TYPE_CHECKING:
    from lsr.app import AgentRuntime


class Coordinator:
    def __init__(self, app: "AgentRuntime"):
        self.app = app
        self.limit = (
            app.settings.runtime.max_concurrent_runs if app.features.parallel_sessions else 1
        )
        self.capacity = asyncio.Semaphore(self.limit)
        self.llm_capacity = asyncio.Semaphore(app.settings.runtime.max_concurrent_llm_calls)
        self.owners: dict[str, str] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self.held: set[str] = set()
        self.waiters: set[asyncio.Event] = set()
        self.closing = False
        self.active = 0
        self.max_active = 0
        self.dispatch_lock = asyncio.Lock()
        self.deadlines: dict[str, asyncio.TimerHandle] = {}
        self.deadline_tasks: set[asyncio.Task] = set()
        self.dispatch_counts: dict[str, int] = {}

    def clear_deadline(self, run_id: str):
        handle = self.deadlines.pop(run_id, None)
        if handle:
            handle.cancel()

    def schedule_deadline(self, run: Run):
        if run.id in self.deadlines:
            return

        def launch():
            if self.closing:
                return
            task = asyncio.create_task(self.expire(run.id), name="lsr-deadline-" + run.id)
            self.deadline_tasks.add(task)
            task.add_done_callback(self.deadline_tasks.discard)

        self.deadlines[run.id] = asyncio.get_running_loop().call_later(
            max(0, run.deadline_at - now()), launch
        )

    async def expire(self, run_id: str):
        run = await self.app.store.run(run_id)
        if run.status in {RunStatus.SUSPENDED, RunStatus.INTERRUPTED}:
            self.clear_deadline(run_id)
            return
        if run.status not in TERMINAL:
            await self.app.finish(
                run_id,
                RunStatus.FAILED,
                error={"code": "timeout", "message": "Run deadline exceeded"},
            )
            driver = self.tasks.get(run_id)
            if driver:
                driver.cancel()
            self.notify()
            await self.dispatch()

    def notify(self) -> None:
        self.app.events.notify()
        for waiter in self.waiters:
            waiter.set()

    async def dispatch(self) -> None:
        async with self.dispatch_lock:
            while await self._dispatch():
                pass

    async def _dispatch(self) -> None:
        if self.closing:
            return
        rows = await self.app.store.query(
            "SELECT r.data,s.status AS session_status FROM runs r JOIN sessions s ON s.id=r.session_id "
            "WHERE r.status IN ('QUEUED','WAITING') ORDER BY r.rowid"
        )
        if self.app.features.priority_scheduling:
            unblocking = {
                r["dependency_id"]
                for r in await self.app.store.query(
                    "SELECT DISTINCT d.dependency_id FROM run_dependencies d JOIN runs r ON r.id=d.run_id WHERE r.status='QUEUED'"
                )
            }

            def rank(row):
                run = Run.model_validate_json(row["data"])
                priority = {"interactive": 0, "normal": 1, "background": 2}.get(
                    run.priority_hint, 1
                )
                age = int((now() - run.created_at) / 2)
                boost = int(run.id in unblocking)
                return (
                    max(0, priority - age - boost),
                    self.dispatch_counts.get(run.correlation_id, 0),
                    run.created_at,
                )

            rows.sort(key=rank)
        dependency_failed = False
        for row in rows:
            run = Run.model_validate_json(row["data"])
            self.schedule_deadline(run)
            if row["session_status"] != SessionStatus.ACTIVE:
                continue
            if run.id in self.tasks or run.session_id in self.owners:
                continue
            ready = await self.app.store.tx(lambda db, run=run: readiness(db, run))
            if ready == "FAILED":
                await self.app.finish(
                    run.id,
                    RunStatus.FAILED,
                    error={
                        "code": "dependency_failed",
                        "message": "A required dependency did not succeed",
                    },
                )
                dependency_failed = True
                continue
            if ready == "BLOCKED":
                continue
            if run.dependency_status == "BLOCKED":

                def mark_ready(db, rid=run.id):
                    current = get_run(db, rid)
                    current.dependency_status = "READY"
                    save_run(db, current)
                    event(
                        db,
                        get_session(db, current.session_id),
                        "dependency.ready",
                        current,
                        {
                            "dependency_ids": current.depends_on,
                            "duration": elapsed_event(
                                db, current.id, "run.queued", current.created_at, first=True
                            ),
                        },
                    )

                await self.app.store.tx(mark_ready)
            # Suspended/interrupted head runs keep Single Writer ownership even without a task.
            blockers = await self.app.store.query(
                "SELECT id FROM runs WHERE session_id=? AND status NOT IN "
                "('SUCCEEDED','FAILED','CANCELLED') AND rowid < (SELECT rowid FROM runs WHERE id=?)",
                (run.session_id, run.id),
            )
            if blockers or run.id in self.tasks or run.session_id in self.owners:
                continue

            def mark_run_ready(db, rid=run.id):
                current = get_run(db, rid)
                if current.status not in {RunStatus.QUEUED, RunStatus.WAITING}:
                    return False
                if current.ready_at is None:
                    current.ready_at = now()
                    save_run(db, current)
                    event(db, get_session(db, current.session_id), "run.ready", current)
                return True

            if not await self.app.store.tx(mark_run_ready):
                continue
            if run.status != RunStatus.WAITING:
                if self.active >= self.limit or self.capacity.locked():
                    continue
                await self.acquire(run.id)
            self.owners[run.session_id] = run.id
            self.dispatch_counts[run.correlation_id] = (
                self.dispatch_counts.get(run.correlation_id, 0) + 1
            )
            task = asyncio.create_task(self._drive(run.id), name="lsr-run-" + run.id)
            self.tasks[run.id] = task
        return dependency_failed

    async def acquire(self, run_id: str) -> None:
        await self.capacity.acquire()
        self.held.add(run_id)
        self.active += 1
        self.max_active = max(self.max_active, self.active)

    def release(self, run_id: str) -> None:
        if run_id in self.held:
            self.held.remove(run_id)
            self.active -= 1
            self.capacity.release()

    async def yield_capacity(self, run_id: str):
        """Cooperative fairness at a complete tool/protocol checkpoint."""
        if not self.app.features.priority_scheduling or run_id not in self.held:
            return

        def eligible(db):
            current = get_run(db, run_id)
            # Dispatch already selected this run. Let it perform its first unit
            # of work before fairness can put it back behind another queued run.
            if current.usage.steps == 0:
                return False

            def priority(item):
                base = {"interactive": 0, "normal": 1, "background": 2}.get(item.priority_hint, 1)
                return max(0, base - int((now() - item.created_at) / 2))

            for row in db.execute(
                "SELECT r.data FROM runs r JOIN sessions s ON s.id=r.session_id WHERE r.status='QUEUED' AND s.status='ACTIVE' AND r.session_id!=? ORDER BY r.rowid",
                (current.session_id,),
            ):
                candidate = Run.model_validate_json(row["data"])
                if candidate.id in self.tasks or candidate.session_id in self.owners:
                    continue
                earlier = db.execute(
                    "SELECT 1 FROM runs WHERE session_id=? AND status NOT IN ('SUCCEEDED','FAILED','CANCELLED') AND rowid<(SELECT rowid FROM runs WHERE id=?)",
                    (candidate.session_id, candidate.id),
                ).fetchone()
                if (
                    not earlier
                    and readiness(db, candidate) == "READY"
                    and priority(candidate) <= priority(current)
                ):
                    return True
            return False

        if not await self.app.store.tx(eligible):
            return

        async def record(kind):
            await self.app.store.tx(
                lambda db: event(
                    db, get_session(db, get_run(db, run_id).session_id), kind, get_run(db, run_id)
                )
            )

        self.release(run_id)
        await record("run.execution.paused")
        await self.dispatch()
        await self.acquire(run_id)
        await record("run.execution.resumed")

    async def _drive(self, run_id: str) -> None:
        app = self.app
        initial = await app.store.run(run_id)
        try:
            async with asyncio.timeout(max(0, initial.deadline_at - now())):
                if initial.status != RunStatus.WAITING:
                    if run_id not in self.held:
                        await self.acquire(run_id)
                    await app.store.tx(
                        lambda db: transition(db, get_run(db, run_id), RunStatus.RUNNING)
                    )
                    self.notify()
                await app.execute(run_id)
        except asyncio.CancelledError:
            # cancel() or shutdown() persists the explicit status before cancelling the task.
            raise
        except TimeoutError:
            await app.finish(
                run_id,
                RunStatus.FAILED,
                error={"code": "timeout", "message": "Run deadline exceeded"},
            )
        except Exception as exc:
            from lsr.errors import LSRError

            if (await app.store.run(run_id)).status == RunStatus.SUSPENDED:
                return

            def meaningful(error):
                if isinstance(error, BaseExceptionGroup):
                    leaves = [meaningful(item) for item in error.exceptions]
                    return next((item for item in leaves if isinstance(item, LSRError)), leaves[0])
                return error

            failure = meaningful(exc)
            code = failure.code if isinstance(failure, LSRError) else "execution_error"
            msg = str(failure) if isinstance(failure, LSRError) else "Run execution failed"
            await app.finish(
                run_id,
                RunStatus.FAILED,
                error={"code": code, "message": msg, "exception_type": type(exc).__name__},
            )
        finally:
            self.release(run_id)
            self.owners.pop(initial.session_id, None)
            self.tasks.pop(run_id, None)
            self.notify()
            if not self.closing:
                await self.dispatch()

    async def wait(
        self,
        run_ids: list[str],
        mode: str = "all",
        timeout: float | None = None,
        caller_run_id: str | None = None,
        tool_record_id: str | None = None,
    ) -> dict:
        if not run_ids:
            raise Conflict("wait requires at least one run")
        if (
            mode not in {"all", "any"}
            or timeout is not None
            and (timeout < 0 or not math.isfinite(timeout))
        ):
            raise Conflict("Invalid wait mode or timeout")
        run_ids = list(dict.fromkeys(run_ids))
        app = self.app
        deadline = now() + timeout if timeout is not None else None

        def resume_writer(db):
            caller = get_run(db, caller_run_id)
            if caller.status != RunStatus.WAITING:
                raise Conflict("Waiting run changed state")
            transition(db, caller, RunStatus.QUEUED)
            transition(db, caller, RunStatus.RUNNING)
            event(db, get_session(db, caller.session_id), "run.resumed", caller)
            if not condition.get("tool_record_id"):
                db.execute("DELETE FROM wait_conditions WHERE run_id=?", (caller_run_id,))

        if caller_run_id:

            def register(db):
                caller = get_run(db, caller_run_id)
                session = get_session(db, caller.session_id)
                targets = [get_run(db, rid) for rid in run_ids]
                for target in targets:
                    other = get_session(db, target.session_id)
                    app.authorize_session(session, other)
                    if target.id == caller_run_id or (
                        target.session_id == caller.session_id and target.status not in TERMINAL
                    ):
                        raise Deadlock(
                            "Cannot wait for self or a queued writer in the same session"
                        )
                    ancestor = session.parent_session_id
                    while ancestor:
                        if ancestor == target.session_id and target.status not in TERMINAL:
                            raise Deadlock("Cannot wait for an active ancestor")
                        ancestor = get_session(db, ancestor).parent_session_id
                validate_graph(db, {caller_run_id: run_ids})
                # Recovery retains the original absolute wait deadline.
                existing = db.execute(
                    "SELECT data FROM wait_conditions WHERE run_id=?", (caller_run_id,)
                ).fetchone()
                condition = (
                    json.loads(existing["data"])
                    if existing
                    else {
                        "run_ids": run_ids,
                        "mode": mode,
                        "deadline_at": deadline,
                        "status": "WAITING",
                        "created_at": now(),
                    }
                )
                if condition.get("tool_record_id") not in {None, tool_record_id}:
                    raise Conflict("Another tool call owns the session wait boundary")
                if condition.get("status") == "COMPLETED":
                    return condition
                if (
                    tool_record_id
                    and db.execute(
                        "SELECT 1 FROM tool_calls WHERE id=? AND run_id=?",
                        (tool_record_id, caller_run_id),
                    ).fetchone()
                ):
                    condition["tool_record_id"] = tool_record_id
                db.execute(
                    "INSERT OR REPLACE INTO wait_conditions VALUES (?,?)",
                    (caller_run_id, json.dumps(condition)),
                )
                if caller.status != RunStatus.WAITING:
                    transition(db, caller, RunStatus.WAITING)
                checkpoint(db, caller_run_id)
                event(
                    db,
                    session,
                    "wait.registered",
                    caller,
                    {
                        "run_ids": condition["run_ids"],
                        "mode": condition["mode"],
                        "deadline_at": condition["deadline_at"],
                    },
                )
                return condition

            condition = await app.store.tx(register)
            deadline = condition["deadline_at"]
            run_ids, mode = condition["run_ids"], condition["mode"]
            if condition.get("status") == "COMPLETED":
                if (await app.store.run(caller_run_id)).status == RunStatus.WAITING:
                    await self.acquire(caller_run_id)
                    await app.store.tx(lambda db: resume_writer(db))
                return condition["result"]
            self.release(caller_run_id)
            await self.dispatch()
            self.notify()
        wake = asyncio.Event()
        self.waiters.add(wake)
        try:
            while True:
                wake.clear()
                runs = [await app.store.run(rid) for rid in run_ids]
                completed = [run for run in runs if run.status in TERMINAL]
                timed_out = deadline is not None and now() >= deadline
                satisfied = len(completed) == len(runs) if mode == "all" else bool(completed)
                if satisfied or timed_out:
                    break
                try:
                    async with asyncio.timeout(
                        None if deadline is None else max(0, deadline - now())
                    ):
                        await wake.wait()
                except TimeoutError:
                    continue

            def describe(run):
                return {
                    "run_id": run.id,
                    "session_id": run.session_id,
                    "status": run.status,
                    "result_summary": run.result,
                    "artifact_refs": run.result_artifact_ids,
                    "error": run.error,
                }

            result = {
                "completed_runs": [describe(r) for r in completed],
                "pending_runs": [describe(r) for r in runs if r.status not in TERMINAL],
                "failed_runs": [describe(r) for r in runs if r.status == RunStatus.FAILED],
                "cancelled_runs": [describe(r) for r in runs if r.status == RunStatus.CANCELLED],
                "timed_out": timed_out and not satisfied,
            }
            if caller_run_id:

                def snapshot_result(db):
                    caller = get_run(db, caller_run_id)
                    if caller.status != RunStatus.WAITING:
                        raise Conflict("Waiting run changed state")
                    condition["status"] = "COMPLETED"
                    condition["result"] = result
                    db.execute(
                        "UPDATE wait_conditions SET data=? WHERE run_id=?",
                        (json.dumps(condition), caller_run_id),
                    )
                    event(
                        db,
                        get_session(db, caller.session_id),
                        "wait.completed",
                        caller,
                        {
                            "duration": elapsed_event(
                                db, caller.id, "run.waiting", condition["created_at"]
                            ),
                            "run_ids": run_ids,
                            "completed_run_ids": [run.id for run in completed],
                            "mode": mode,
                            "timed_out": result["timed_out"],
                        },
                    )

                await app.store.tx(snapshot_result)
                await self.acquire(caller_run_id)
                await app.store.tx(resume_writer)
                self.notify()
            return result
        finally:
            self.waiters.discard(wake)

    async def cancel(self, run_id: str, cascade: bool = False, reason: str = "") -> dict:
        await self.cancel_many([run_id], cascade=cascade, reason=reason)
        return {"run_id": run_id, "status": (await self.app.store.run(run_id)).status}

    async def cancel_many(
        self, run_ids, *, cascade=False, reason="", ctx=None, task_scope=False, join_tasks=False
    ):
        def cancel(db):
            ids = list(dict.fromkeys(run_ids))
            for rid in list(ids):
                root = get_run(db, rid)
                if task_scope:
                    rows = db.execute(
                        "WITH RECURSIVE scope(id) AS (SELECT ? UNION ALL SELECT b.child_run_id FROM budget_reservations b JOIN scope s ON b.parent_run_id=s.id) SELECT id FROM scope",
                        (rid,),
                    )
                elif cascade:
                    rows = db.execute(
                        "WITH RECURSIVE children(id) AS (SELECT id FROM sessions WHERE parent_id=? UNION ALL SELECT s.id FROM sessions s JOIN children c ON s.parent_id=c.id) SELECT r.id FROM runs r JOIN children c ON r.session_id=c.id",
                        (root.session_id,),
                    )
                else:
                    rows = []
                ids.extend(row["id"] for row in rows)
            ids = list(dict.fromkeys(ids))
            # Validate every permission before changing any state, in this same transaction.
            if ctx:
                for rid in ids:
                    self.app.rpc.target(db, ctx, get_run(db, rid).session_id)
            for rid in ids:
                self.app.finish_in_transaction(
                    db,
                    rid,
                    RunStatus.CANCELLED,
                    error={"code": "cancelled", "message": reason or "Cancellation requested"},
                )
            return ids

        ids = await self.app.store.tx(cancel)
        drivers = []
        for rid in ids:
            self.clear_deadline(rid)
            task = self.tasks.get(rid)
            if task and task is not asyncio.current_task():
                task.cancel()
                drivers.append(task)
        if join_tasks:
            await asyncio.gather(*drivers, return_exceptions=True)
        # Do not join: a cancellation RPC can be executing inside one of these drivers.
        self.notify()
        await self.dispatch()
        return [
            {"run_id": rid, "status": (await self.app.store.run(rid)).status} for rid in run_ids
        ]

    async def suspend(self, run_id: str, idempotency: tuple[str, str] | None = None) -> dict:
        def request(db):
            if idempotency:
                previous = db.execute(
                    "SELECT result FROM idempotency WHERE scope=? AND key=?", idempotency
                ).fetchone()
                if previous:
                    return json.loads(previous["result"])
            run = get_run(db, run_id)
            if run.status != RunStatus.RUNNING:
                raise Conflict("Suspend is supported at active execution boundaries")
            run.suspend_requested = True
            save_run(db, run)
            event(db, get_session(db, run.session_id), "run.suspend_requested", run)
            result = {"run_id": run_id, "status": run.status, "suspend_requested": True}
            if idempotency:
                db.execute(
                    "INSERT INTO idempotency VALUES (?,?,?)", (*idempotency, json.dumps(result))
                )
            return result

        return await self.app.store.tx(request)

    async def resume(self, run_id: str, idempotency: tuple[str, str] | None = None) -> dict:
        def resume(db):
            if idempotency:
                previous = db.execute(
                    "SELECT result FROM idempotency WHERE scope=? AND key=?", idempotency
                ).fetchone()
                if previous:
                    return json.loads(previous["result"])
            run = get_run(db, run_id)
            if run.status not in {RunStatus.SUSPENDED, RunStatus.INTERRUPTED}:
                raise Conflict("Only suspended or interrupted runs can resume")
            if (
                run.checkpoint_id
                and not db.execute(
                    "SELECT 1 FROM checkpoints WHERE id=? AND run_id=? AND session_id=?",
                    (run.checkpoint_id, run.id, run.session_id),
                ).fetchone()
            ):
                raise Conflict("Run checkpoint is missing or belongs to a different execution")
            uncertain = db.execute(
                "SELECT 1 FROM tool_calls WHERE run_id=? AND (status='UNKNOWN' OR "
                "(status='RUNNING' AND side_effect='NON_IDEMPOTENT_WRITE'))",
                (run_id,),
            ).fetchone()
            if uncertain:
                raise Conflict("Uncertain side effect requires trusted resolve_tool() confirmation")
            if now() >= run.deadline_at or any(value < 0 for value in remaining(db, run).values()):
                raise BudgetExceeded("Run has no remaining deadline or resource budget")
            available = remaining(db, run)
            pending = db.execute(
                "SELECT 1 FROM tool_calls WHERE run_id=? AND status!='COMPLETED'", (run_id,)
            ).fetchone()
            if pending and available["tool_calls"] <= 0:
                raise BudgetExceeded("Pending tools exceed the remaining tool budget")
            if any(
                available[key] <= 0
                for key in ["steps", "llm_calls", "input_tokens", "output_tokens", "total_tokens"]
            ):
                raise BudgetExceeded("Run cannot make another inference within its budget")
            run.suspend_requested = False
            run.attempt += 1
            run.error = None
            session = get_session(db, run.session_id)
            if session.status == SessionStatus.ARCHIVED:
                raise PermissionDenied("Archived session cannot resume")
            session.status = SessionStatus.ACTIVE
            save_session(db, session)
            transition(db, run, RunStatus.QUEUED)
            settle(db, run_id)
            event(db, session, "run.resumed", run)
            result = {"run_id": run_id, "status": "QUEUED"}
            if idempotency:
                db.execute(
                    "INSERT INTO idempotency VALUES (?,?,?)", (*idempotency, json.dumps(result))
                )
            return result

        result = await self.app.store.tx(resume)
        await self.dispatch()
        self.notify()
        return result

    async def close(self) -> None:
        self.closing = True
        for handle in self.deadlines.values():
            handle.cancel()
        self.deadlines.clear()
        deadline_tasks = list(self.deadline_tasks)
        for task in deadline_tasks:
            task.cancel()
        await asyncio.gather(*deadline_tasks, return_exceptions=True)
        for run_id in list(self.tasks):

            def interrupt(db, rid=run_id):
                run = get_run(db, rid)
                if run.status == RunStatus.RUNNING:
                    transition(db, run, RunStatus.INTERRUPTED)

            await self.app.store.tx(interrupt)
        for task in list(self.tasks.values()):
            task.cancel()
        await asyncio.gather(*list(self.tasks.values()), return_exceptions=True)
        self.notify()
