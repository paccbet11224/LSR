"""Append-only accounting for the user's explicitly uncapped experiment.

Unknown requests retain an estimated reservation. Credentials and HTTP headers
are never written. Every actual HTTP attempt, including retries, is recorded.
"""

import asyncio
import gzip
import json
import math
import os
import time
from pathlib import Path
from uuid import uuid4

from benchmarks.real_compare import ACTIVE_REQUEST, EvaluationProvider
from lsr.context import estimate


class JournalMeter:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "requests.jsonl"
        self.requests = []
        self.exhausted = False
        self.max_calls = self.max_tokens = None
        self.http_capacity = asyncio.Semaphore(3)
        self.cooldown_until = 0.0
        by_id = {}
        if self.path.exists():
            lines = self.path.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                try:
                    record = json.loads(line)
                except ValueError:
                    if i != len(lines) - 1:
                        raise ValueError("Corrupt accounting journal") from None
                    # A crashed final append cannot erase the last durable reservation.
                    self.path.write_text("\n".join(lines[:i]) + "\n", encoding="utf-8")
                    break
                by_id[record["id"]] = record
            self.requests = list(by_id.values())

    @property
    def accounted_tokens(self):
        return sum(
            r["actual_tokens"] if r["actual_tokens"] is not None else r["reserved_tokens"]
            for r in self.requests
        )

    def append(self, record):
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def archive(self, identifier, suffix, value):
        directory = self.directory / "http"
        directory.mkdir(exist_ok=True)
        with gzip.open(
            directory / f"{identifier}.{suffix}.json.gz", "wt", encoding="utf-8"
        ) as stream:
            json.dump(value, stream, ensure_ascii=False)

    def reserve(self, request, sample_id, body):
        record = dict(
            id=uuid4().hex,
            sample_id=sample_id,
            run_id=request.metadata.get("run_id"),
            session_id=request.metadata.get("session_id"),
            started_monotonic=time.monotonic(),
            started_at=time.time(),
            duration=None,
            status_code=None,
            actual_tokens=None,
            input_tokens=None,
            output_tokens=None,
            cached_tokens=0,
            cohort_admission_wait_seconds=request.metadata.pop("cohort_admission_wait_seconds", 0),
            cohort_cooldown_wait_seconds=request.metadata.pop("cohort_cooldown_wait_seconds", 0),
            reserved_tokens=math.ceil(
                estimate([body.get("messages", []), body.get("tools", [])]) * 1.25
            )
            + body.get("max_tokens", body.get("max_completion_tokens", 0)),
        )
        self.archive(record["id"], "request", body)
        self.append(record)  # Durably reserve BEFORE HTTP sends.
        self.requests.append(record)
        return record

    def summary(self):
        actual = [r for r in self.requests if r["actual_tokens"] is not None]
        return dict(
            max_calls=None,
            max_tokens=None,
            authorization="explicitly_uncapped",
            requests=len(self.requests),
            actual_tokens=sum(r["actual_tokens"] for r in actual),
            accounted_tokens=self.accounted_tokens,
            unknown_usage_requests=len(self.requests) - len(actual),
            input_tokens=sum(r["input_tokens"] or 0 for r in actual),
            output_tokens=sum(r["output_tokens"] or 0 for r in actual),
            cached_tokens=sum(r["cached_tokens"] or 0 for r in actual),
            http_errors=sum(
                r["status_code"] is None or r["status_code"] >= 400 for r in self.requests
            ),
            served_models=sorted(
                {r["served_model"] for r in self.requests if r.get("served_model")}
            ),
            cohort_http_concurrency_limit=3,
        )


class JournalProvider(EvaluationProvider):
    async def generate(self, request):
        started = time.monotonic()
        async with self.meter.http_capacity:
            request.metadata["cohort_admission_wait_seconds"] = time.monotonic() - started
            return await super().generate(request)

    async def before_http(self, request):
        # One transport gate spans all runtimes. It makes no model task decisions.
        started = time.monotonic()
        # This is a renewed time deadline, not polling an external completion state.
        while self.meter.cooldown_until > time.monotonic():  # noqa: ASYNC110
            await asyncio.sleep(min(30, self.meter.cooldown_until - time.monotonic()))
        ACTIVE_REQUEST.get().metadata["cohort_cooldown_wait_seconds"] = time.monotonic() - started
        await super().before_http(request)

    async def after_http(self, response):
        try:
            await super().after_http(response)
        finally:
            record = response.request.extensions["evaluation_record"]
            if response.status_code == 429:
                try:
                    delay = min(120, max(30, float(response.headers.get("retry-after", "30"))))
                except ValueError:
                    delay = 30
                self.meter.cooldown_until = max(self.meter.cooldown_until, time.monotonic() + delay)
                record["cohort_cooldown_seconds"] = delay
            self.meter.append(record)
            # Successful responses contain model output/usage, never credentials.
            # Provider error bodies are excluded because third-party errors can echo headers.
            if response.is_success:
                try:
                    data = response.json()
                    self.meter.archive(
                        record["id"],
                        "response",
                        {k: data.get(k) for k in ("id", "model", "choices", "usage")},
                    )
                except ValueError:
                    pass
