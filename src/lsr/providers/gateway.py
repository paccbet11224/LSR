"""Runtime-wide, durable sliding-window RPM/TPM admission and usage reconciliation."""

import asyncio
import time

from lsr.budget import remaining
from lsr.errors import BudgetExceeded
from lsr.models import now, uid
from lsr.storage import event, get_run, get_session, save_run


class LLMGateway:
    def __init__(self, app):
        self.app = app
        self.config = app.settings.llm
        self.waiters: set[asyncio.Event] = set()

    def release_attempt(self, request):
        if request.metadata.pop("llm_permit_held", False):
            self.app.coordinator.llm_capacity.release()

    async def admit(self, request, estimated_input, before_send=None):
        app, cfg = self.app, self.config
        requested = estimated_input + request.max_output_tokens
        enabled = app.features.rate_limit_aware
        if cfg.tokens_per_minute and requested > cfg.tokens_per_minute:
            raise BudgetExceeded("One request exceeds the configured provider TPM capacity")
        started = time.monotonic()
        wake = asyncio.Event()
        self.waiters.add(wake)
        try:
            while True:
                wake.clear()
                queued = time.monotonic()
                await app.coordinator.llm_capacity.acquire()
                request.metadata["llm_permit_held"] = True
                request.metadata["capacity_queue_duration"] = (
                    request.metadata.get("capacity_queue_duration", 0) + time.monotonic() - queued
                )

                def admission(db):
                    stamp = now()
                    rows = db.execute(
                        "SELECT * FROM provider_requests WHERE provider=? AND admitted_at>? ORDER BY admitted_at",
                        (cfg.provider, stamp - cfg.rate_window_seconds),
                    ).fetchall()
                    rpm = cfg.requests_per_minute and len(rows) >= cfg.requests_per_minute
                    tokens = sum(
                        r["actual_tokens"]
                        if enabled and r["actual_tokens"] is not None
                        else r["reserved_tokens"]
                        for r in rows
                    )
                    tpm = cfg.tokens_per_minute and tokens + requested > cfg.tokens_per_minute
                    if rpm or tpm:
                        return None, max(
                            0, rows[0]["admitted_at"] + cfg.rate_window_seconds - stamp
                        )
                    rid = request.metadata["run_id"]
                    run = get_run(db, rid)
                    if run.status != "RUNNING":
                        from lsr.errors import Conflict

                        raise Conflict("Run stopped during provider admission")
                    if now() >= run.deadline_at:
                        raise BudgetExceeded("Run deadline expired before provider admission")
                    record = uid()
                    request.metadata["admitting_request_id"] = record
                    if before_send:
                        before_send(db)
                    db.execute(
                        "INSERT INTO provider_requests(id,provider,run_id,admitted_at,estimated_tokens,reserved_tokens) VALUES (?,?,?,?,?,?)",
                        (record, cfg.provider, rid, stamp, estimated_input, requested),
                    )
                    event(
                        db,
                        get_session(db, run.session_id),
                        "llm.admitted",
                        run,
                        {
                            "request_id": record,
                            "queue_duration": time.monotonic() - started,
                            "estimated_tokens": estimated_input,
                            "reserved_tokens": requested,
                        },
                    )
                    return record, 0

                record, delay = await app.store.tx(admission)
                if record:
                    return record
                # Quota waiters are not in-flight LLM requests; smaller admissible
                # requests can use the execution slot while this one waits.
                self.release_attempt(request)
                try:
                    async with asyncio.timeout(delay):
                        await wake.wait()
                except TimeoutError:
                    pass
        except BaseException:
            self.release_attempt(request)
            raise
        finally:
            self.waiters.discard(wake)

    async def admit_retry(self, request):
        """Transport retries consume shared quotas and the same hierarchical budget."""
        predicted = request.metadata["estimated_input_tokens"]
        self.release_attempt(request)

        def charge(db):
            run = get_run(db, request.metadata["run_id"])
            held = db.execute("SELECT * FROM llm_reservations WHERE run_id=?", (run.id,)).fetchone()
            if held:
                run.usage.input_tokens += held["input_tokens"]
                run.usage.output_tokens += held["output_tokens"]
                run.usage.total_tokens += held["input_tokens"] + held["output_tokens"]
                run.usage.estimated = True
            available = remaining(db, run)
            if (
                available["llm_calls"] < 1
                or available["input_tokens"] < predicted
                or available["output_tokens"] < request.max_output_tokens
                or available["total_tokens"] < predicted + request.max_output_tokens
            ):
                raise BudgetExceeded("Provider retry exceeds remaining run budget")
            run.usage.llm_calls += 1
            save_run(db, run)
            event(
                db,
                get_session(db, run.session_id),
                "llm.retry",
                run,
                {"request_id": request.metadata["admitting_request_id"]},
            )

        record = await self.admit(request, predicted, charge)
        request.metadata["provider_reservation_id"] = record

    async def generate(self, request, estimated_input, before_request):
        queued = time.monotonic()
        try:
            # Admission commits the budget and quota together beside the transport.
            record = await self.admit(request, estimated_input, before_request)
            request.metadata["estimated_input_tokens"] = estimated_input
            request.metadata["provider_reservation_id"] = record
            self.app.coordinator.notify()
            transport_started = time.monotonic()
            async with asyncio.timeout(request.timeout):
                response = await self.app.provider.generate(request)
        finally:
            self.release_attempt(request)
        request.metadata["transport_duration"] = time.monotonic() - transport_started
        duration = time.monotonic() - queued
        actual = (
            max(
                response.usage.total_tokens,
                response.usage.input_tokens + response.usage.output_tokens,
            )
            if response.usage and not response.usage.estimated
            else None
        )
        cached = response.usage.cached_tokens if response.usage else 0

        def settle(db):
            db.execute(
                "UPDATE provider_requests SET actual_tokens=?,cached_tokens=? WHERE id=?",
                (actual, cached, request.metadata["provider_reservation_id"]),
            )
            run = get_run(db, request.metadata["run_id"])
            event(
                db,
                get_session(db, run.session_id),
                "llm.gateway.completed",
                run,
                {
                    "request_id": request.metadata["provider_reservation_id"],
                    "duration": duration,
                    "actual_tokens": actual,
                    "cached_tokens": cached,
                    "usage_estimated": response.usage.estimated if response.usage else True,
                },
            )

        await self.app.store.tx(settle)
        for wake in self.waiters:
            wake.set()
        return response
