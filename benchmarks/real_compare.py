"""Paired real-model V1/V2 evaluation with durable evidence and a shared call cap."""

import argparse
import asyncio
import contextvars
import hashlib
import json
import logging
import math
import os
import re
import statistics
import time
import tomllib
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from pydantic import Field

from lsr import AgentRuntime, Settings
from lsr.config import StorageConfig
from lsr.context import estimate
from lsr.credentials import CredentialError, CredentialStore
from lsr.errors import BudgetExceeded, ValidationError
from lsr.launcher import normalize_base_url
from lsr.models import Budget, Record
from lsr.providers.openai_compatible import OpenAICompatibleProvider
from lsr.tools.registry import SideEffect, ToolDefinition
from lsr.tracing import analyze

from .real_cases import RULES, SCENARIOS, calculate, fixture, prompt, score

ACTIVE_REQUEST = contextvars.ContextVar("evaluation_request", default=None)
SESSION_CONDITIONS = {
    "single_session": {"delegation": False, "parallel_sessions": False},
    "multi_session": {},
}
BASE_INSTRUCTIONS = (
    "Complete the user's task accurately. Use the exact integer calculator when useful. "
    "Do not fabricate tool observations or claim required children finished before they do. "
    "All sessions share these audit rules, so concise child objectives can reference them. "
    "The global objective is background: a child must solve only its assigned objective, not repeat the parent's delegation. "
    "Keep tool-call commentary empty or very short; do not copy records into spawn arguments. "
    "When delegating shared inputs, pass their names so children read them themselves; do not pre-read or transcribe their records. "
    "Consume returned child results directly; do not add summary artifacts or re-audit successful children without a concrete discrepancy. "
    "No extra skill loading is needed for these self-contained tasks. Return only the requested JSON without explanation.\n"
    + RULES
)


class ReadInput(Record):
    name: str


class Calculation(Record):
    expression: str = Field(min_length=1, max_length=3000)


@dataclass
class Meter:
    max_calls: int
    max_tokens: int
    requests: list[dict] = field(default_factory=list)
    exhausted: bool = False

    @property
    def accounted_tokens(self):
        return sum(
            r["actual_tokens"] if r["actual_tokens"] is not None else r["reserved_tokens"]
            for r in self.requests
        )

    def reserve(self, request, sample_id, body):
        amount = math.ceil(
            estimate([body.get("messages", []), body.get("tools", [])]) * 1.25
        ) + body.get("max_tokens", body.get("max_completion_tokens", 0))
        if len(self.requests) >= self.max_calls or self.accounted_tokens + amount > self.max_tokens:
            self.exhausted = True
            raise BudgetExceeded("Real evaluation cohort call/token cap reached")
        record = dict(
            id=uuid4().hex,
            sample_id=sample_id,
            run_id=request.metadata.get("run_id"),
            session_id=request.metadata.get("session_id"),
            started_monotonic=time.monotonic(),
            duration=None,
            status_code=None,
            reserved_tokens=amount,
            actual_tokens=None,
            input_tokens=None,
            output_tokens=None,
            cached_tokens=0,
        )
        self.requests.append(record)
        return record


class EvaluationProvider(OpenAICompatibleProvider):
    def __init__(self, config, meter, sample_id):
        super().__init__(config)
        self.meter, self.sample_id = meter, sample_id
        self.client.event_hooks["request"].append(self.before_http)
        self.client.event_hooks["response"].append(self.after_http)

    async def before_http(self, request):
        current = ACTIVE_REQUEST.get()
        if current is None:
            raise RuntimeError("Evaluation request context is missing")
        request.extensions["evaluation_record"] = self.meter.reserve(
            current, self.sample_id, json.loads(request.content)
        )

    async def after_http(self, response):
        await response.aread()
        record = response.request.extensions["evaluation_record"]
        record["duration"] = time.monotonic() - record["started_monotonic"]
        record["status_code"] = response.status_code
        try:
            body = response.json()
            record["served_model"] = body.get("model")
            record["finish_reason"] = (body.get("choices") or [{}])[0].get("finish_reason")
            usage = body.get("usage")
            if usage and all(
                type(usage.get(k)) is int
                for k in ["prompt_tokens", "completion_tokens", "total_tokens"]
            ):
                record.update(
                    actual_tokens=max(
                        usage["total_tokens"], usage["prompt_tokens"] + usage["completion_tokens"]
                    ),
                    input_tokens=usage["prompt_tokens"],
                    output_tokens=usage["completion_tokens"],
                    cached_tokens=(usage.get("prompt_tokens_details") or {}).get(
                        "cached_tokens", usage.get("prompt_cache_hit_tokens", 0)
                    ),
                    usage_fields=sorted(usage),
                    reasoning_tokens=(usage.get("completion_tokens_details") or {}).get(
                        "reasoning_tokens"
                    ),
                )
        except (ValueError, AttributeError, TypeError):
            pass

    async def generate(self, request):
        token = ACTIVE_REQUEST.set(request)
        try:
            return await super().generate(request)
        finally:
            ACTIVE_REQUEST.reset(token)


@contextmanager
def credentials(config_path):
    contents = Path(config_path).read_text(encoding="utf-8")
    settings = Settings.model_validate(tomllib.loads(contents))
    settings.llm.base_url = normalize_base_url(settings.llm.base_url)
    settings.llm.provider = "openai"
    variable = settings.llm.api_key_env
    previous = os.environ.get(variable)
    secret = previous
    if not secret:
        pointer = next(
            (
                line.removeprefix("# lsr-credential-file: ").strip()
                for line in contents.splitlines()
                if line.startswith("# lsr-credential-file: ")
            ),
            "api-key.dpapi",
        )
        if pointer != "api-key.dpapi" and not re.fullmatch(r"api-key-[a-f0-9]{32}\.dpapi", pointer):
            raise CredentialError("Invalid saved credential reference")
        secret = CredentialStore(Path(config_path).parent / pointer).load()
    if not secret:
        raise CredentialError("No usable local provider credential")
    os.environ[variable] = secret
    try:
        yield settings
    finally:
        if previous is None:
            os.environ.pop(variable, None)
        else:
            os.environ[variable] = previous


def matched_settings(source, profile, root):
    settings = source.model_copy(deep=True)
    settings.profile = "lsr_v2" if profile in SESSION_CONDITIONS else profile
    settings.feature_flags = dict(SESSION_CONDITIONS.get(profile, {}))
    settings.agent.instructions = BASE_INSTRUCTIONS
    settings.agent.default_skills = []
    settings.agent.default_tool_permissions = {
        "session:list",
        "session:inspect",
        "session:spawn",
        "session:send",
        "session:wait",
        "session:cancel",
        "artifact:read",
        "artifact:write",
        "skills:read",
        "eval:read",
        "eval:calculate",
    }
    settings.agent.policy = {"allowed_models": [settings.llm.model]}
    settings.llm.max_retries = 1
    settings.llm.timeout = 60
    settings.llm.temperature = 0
    settings.runtime.max_concurrent_runs = 3
    settings.runtime.max_concurrent_llm_calls = 3
    settings.runtime.max_concurrent_tool_calls = 6
    settings.runtime.max_session_depth = 1
    settings.runtime.output_tokens = 4096
    settings.runtime.final_output_format = "json_object"
    settings.budget = Budget(
        max_steps=60,
        max_llm_calls=60,
        max_tool_calls=160,
        max_input_tokens=600000,
        max_output_tokens=40000,
        max_total_tokens=640000,
        timeout_seconds=180,
        max_child_sessions=8,
    )
    settings.storage = StorageConfig(
        database_path=root / "state.sqlite3",
        workspace_path=root / "workspaces",
        artifact_path=root / "artifacts",
    )
    return settings


class TaskTools:
    def __init__(self, data, recovery=False):
        self.data, self.recovery = data, recovery
        self.restored = False
        self.entered = asyncio.Event()
        self.reads = []

    def register(self, app):
        async def read(ctx, args):
            if args.name not in self.data:
                raise ValidationError(
                    "Unknown evaluation input; available names: north, central, south, allocation_policy"
                )
            self.reads.append(
                dict(
                    name=args.name,
                    run_id=ctx.run_id,
                    session_id=ctx.session_id,
                    call_id=ctx.call_id,
                    completed=False,
                )
            )
            record = self.reads[-1]
            self.entered.set()
            if self.recovery and not self.restored:
                await asyncio.Event().wait()
            record["completed"] = True
            return self.data[args.name]

        async def compute(ctx, args):
            try:
                return {"value": calculate(args.expression)}
            except (ValueError, SyntaxError, ZeroDivisionError, RecursionError) as error:
                raise ValidationError(
                    "Use a bounded integer expression with + - * // % and parentheses"
                ) from error

        app.registry.register(
            ToolDefinition(
                "eval.read_input",
                "Read one immutable benchmark input: north, central, south, allocation_policy. These contain data and rules, never oracle answers.",
                ReadInput,
                read,
                frozenset({"eval:read"}),
                SideEffect.READ_ONLY,
                True,
                resource_access={"evaluation-inputs": "read"},
            )
        )
        app.registry.register(
            ToolDefinition(
                "eval.calculate",
                "Evaluate an exact integer expression with + - * // % and parentheses. For ceil(a/b) with positive integers use (a+b-1)//b.",
                Calculation,
                compute,
                frozenset({"eval:calculate"}),
                SideEffect.READ_ONLY,
                True,
                resource_access={},
            )
        )


async def collect(app, run_id, tools, name, directory, started, recovery_exercised):
    outcome = await app.task_api.wait(run_id, timeout=0)
    all_runs = await app.task_api.inspect(run_id)
    final = await app.store.run(run_id)
    quality = score(name, final.result, tools.data)
    reads = {r["name"] for r in tools.reads if r["completed"]}
    needed = (
        set()
        if name == "direct"
        else {"north", "allocation_policy"}
        if name == "dependency_chain"
        else {"north"}
        if name == "recovery"
        else {"north", "central", "south"}
    )
    checks = {"authorized_inputs_read": needed <= reads}
    children = [r for r in all_runs if r.id != run_id]
    if name == "parallel_sessions":
        checks["three_child_sessions"] = len({r.session_id for r in children}) == 3
    if name == "dependency_chain":
        checks["two_child_sessions"] = len({r.session_id for r in children}) == 2
        upstream = [
            r
            for r in children
            if any(x["run_id"] == r.id and x["name"] == "north" for x in tools.reads)
        ]
        downstream = [
            r
            for r in children
            if any(x["run_id"] == r.id and x["name"] == "allocation_policy" for x in tools.reads)
        ]
        checks["downstream_started_after_upstream"] = bool(
            upstream
            and downstream
            and upstream[0].finished_at
            and downstream[0].started_at >= upstream[0].finished_at
        )
    if name == "recovery":
        checks["single_session_recovery"] = not children
        checks["recovery_exercised"] = recovery_exercised
        completed_ids = [r["call_id"] for r in tools.reads if r["completed"]]
        checks["no_duplicate_completed_read"] = len(completed_ids) == len(set(completed_ids))
    result = await app.task_api.export(run_id, directory / "result.json", directory / "trace.jsonl")
    events = []
    for line in (directory / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        events.append(json.loads(line))
    analysis = analyze(
        events, app.coordinator.limit, app.settings.runtime.max_concurrent_tool_calls
    )
    raw_messages = await app.store.query(
        "SELECT data FROM messages WHERE run_id=? AND role='assistant' ORDER BY position DESC LIMIT 1",
        (run_id,),
    )
    return dict(
        execution_succeeded=outcome["succeeded"],
        task_success=outcome["succeeded"] and quality["correct"] and all(checks.values()),
        quality=quality,
        contract_checks=checks,
        latency_seconds=time.monotonic() - started,
        usage=outcome["usage"],
        run_count=len(all_runs),
        child_sessions=len({r.session_id for r in children}),
        run_errors=[r.error for r in all_runs if r.error],
        result=final.result,
        analysis=analysis,
        recovery_exercised=recovery_exercised,
        result_file=str(directory / "result.json"),
        trace_file=str(directory / "trace.jsonl"),
        artifacts=len(result["artifacts"]),
        input_reads=tools.reads,
        raw_result=json.loads(raw_messages[0]["data"]).get("content") or "" if raw_messages else "",
    )


async def sample(source, profile, scenario, seed, directory, meter, sample_id):
    directory.mkdir(parents=True, exist_ok=True)
    data = fixture(seed)
    instruction = prompt(scenario)
    (directory / "inputs.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (directory / "task.txt").write_text(instruction, encoding="utf-8")
    settings = matched_settings(source, profile, directory)
    public = settings.model_dump(mode="json")
    public["storage"] = {"isolated_sample_directory": True}
    (directory / "config.json").write_text(json.dumps(public, indent=2), encoding="utf-8")
    provider = EvaluationProvider(settings.llm, meter, sample_id)
    tools = TaskTools(data, scenario == "recovery")
    app = AgentRuntime(settings, provider=provider)
    tools.register(app)
    started, exercised = time.monotonic(), False
    async with app:
        root = await app.task_api.submit(instruction)
        if scenario == "recovery":
            entered = asyncio.create_task(tools.entered.wait())
            finished = asyncio.create_task(app.task_api.wait(root.id, timeout=180))
            await asyncio.wait([entered, finished], return_when=asyncio.FIRST_COMPLETED)
            for task in [entered, finished]:
                task.cancel()
            await asyncio.gather(entered, finished, return_exceptions=True)
            exercised = tools.entered.is_set()
            if not exercised:
                return await collect(app, root.id, tools, scenario, directory, started, False)
        else:
            outcome = await app.task_api.wait(root.id, timeout=185)
            if not outcome["completed"]:
                await app.task_api.cancel(root.id)
            return await collect(app, root.id, tools, scenario, directory, started, False)
    tools.restored = True
    restored = AgentRuntime(settings, provider=EvaluationProvider(settings.llm, meter, sample_id))
    tools.register(restored)
    async with restored:
        outcome = await restored.task_api.wait(root.id, timeout=185)
        if not outcome["completed"]:
            await restored.task_api.cancel(root.id)
        return await collect(restored, root.id, tools, scenario, directory, started, exercised)


def summary(samples):
    rows = []
    for scenario in dict.fromkeys(r["scenario"] for r in samples):
        for profile in dict.fromkeys(r["profile"] for r in samples):
            chosen = [r for r in samples if r["scenario"] == scenario and r["profile"] == profile]
            if not chosen:
                continue
            times = sorted(r["latency_seconds"] for r in chosen)
            rows.append(
                dict(
                    scenario=scenario,
                    profile=profile,
                    n=len(chosen),
                    task_success_rate=sum(r["task_success"] for r in chosen) / len(chosen),
                    execution_success_rate=sum(r["execution_succeeded"] for r in chosen)
                    / len(chosen),
                    mean_quality=sum(r["quality"]["score"] for r in chosen) / len(chosen),
                    median_seconds=statistics.median(times),
                    p95_seconds=times[math.ceil(len(times) * 0.95) - 1],
                    median_http_calls=statistics.median(r["http_calls"] for r in chosen),
                    total_tokens=sum(r["provider_tokens"] for r in chosen),
                    max_observed_llm_concurrency=max(r["observed_llm_peak"] for r in chosen),
                )
            )
    return rows


async def run(args, source):
    args.output.mkdir(parents=True, exist_ok=True)
    meter = Meter(args.max_calls, args.max_tokens)
    samples = []
    conditions = getattr(args, "profiles", ["lsr_v1", "lsr_v2"])

    def persist():
        report = dict(
            kind="paired_real_model_fixture_evaluation",
            protocol_version=7,
            output_contract={
                "format": "json_object",
                "normalization": "One validated object; no field invention or correction; raw_result retained",
            },
            source_snapshot=str(Path.cwd()),
            skills_sha256=hashlib.sha256(
                b"".join(
                    p.read_bytes() for p in sorted(Path("src/lsr/skills/builtin").rglob("SKILL.md"))
                )
            ).hexdigest(),
            source_sha256=hashlib.sha256(
                b"".join(p.read_bytes() for p in sorted(Path("src/lsr").rglob("*.py")))
            ).hexdigest(),
            cases_sha256=hashlib.sha256(Path("benchmarks/real_cases.py").read_bytes()).hexdigest(),
            model=source.llm.model,
            provider_host=urlsplit(source.llm.base_url).hostname,
            profiles=conditions,
            baseline=(
                "Same current V2 runtime, model, instructions, skills, task tools and aggregate budget; "
                "single_session disables only delegation and parallel_sessions. "
                "This is not a before/after comparison of the prompt changes."
                if set(conditions) == set(SESSION_CONDITIONS)
                else "lsr_v1 compatibility profile on the shared corrected engine, not the historical 0.1.2 binary"
            ),
            repetitions=args.repetitions,
            max_http_calls=args.max_calls,
            max_accounted_tokens=args.max_tokens,
            meter=meter.requests,
            accounted_tokens=meter.accounted_tokens,
            cap_reached=meter.exhausted,
            planned_samples=args.repetitions * len(args.scenarios) * len(conditions),
            samples=samples,
            summary=summary(samples),
        )
        (args.output / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    for repeat in range(args.repetitions):
        for scenario in args.scenarios:
            # Alternate AB/BA by repetition; each pair uses exactly the same data/task.
            profiles = conditions if repeat % 2 == 0 else list(reversed(conditions))
            for profile in profiles:
                sample_id = f"{scenario}-r{repeat}-{profile}"
                print(json.dumps({"event": "sample.started", "sample": sample_id}), flush=True)
                before = len(meter.requests)
                attempted_at = time.monotonic()
                directory = args.output / "samples" / sample_id
                try:
                    result = await sample(
                        source, profile, scenario, 20261125 + repeat, directory, meter, sample_id
                    )
                except Exception as error:
                    result = dict(
                        execution_succeeded=False,
                        task_success=False,
                        quality={"score": 0.0, "correct": False, "checks": {"completed": False}},
                        contract_checks={},
                        latency_seconds=time.monotonic() - attempted_at,
                        error_type=type(error).__name__,
                        run_errors=[],
                        result="",
                        analysis={},
                    )
                requests = meter.requests[before:]
                intervals = [
                    (r["started_monotonic"], r["started_monotonic"] + r["duration"])
                    for r in requests
                    if r["duration"] is not None
                ]
                from lsr.tracing import peak

                result.update(
                    sample_id=sample_id,
                    scenario=scenario,
                    profile=profile,
                    repeat=repeat,
                    seed=20261125 + repeat,
                    prompt_sha256=hashlib.sha256(prompt(scenario).encode()).hexdigest(),
                    input_sha256=hashlib.sha256(
                        json.dumps(fixture(20261125 + repeat), sort_keys=True).encode()
                    ).hexdigest(),
                    http_calls=len(requests),
                    provider_tokens=sum(r["actual_tokens"] or 0 for r in requests),
                    observed_llm_peak=peak(intervals),
                    http_statuses=[r["status_code"] for r in requests],
                )
                samples.append(result)
                persist()
                print(
                    json.dumps(
                        {
                            "event": "sample.completed",
                            "sample": sample_id,
                            "success": result["task_success"],
                            "quality": result["quality"]["score"],
                            "seconds": result["latency_seconds"],
                            "http_calls": len(requests),
                            "llm_peak": result["observed_llm_peak"],
                            "child_sessions": result.get("child_sessions", 0),
                            "cohort_http_calls": len(meter.requests),
                            "cohort_accounted_tokens": meter.accounted_tokens,
                        }
                    ),
                    flush=True,
                )
                if (
                    meter.exhausted
                    or len(meter.requests) >= meter.max_calls
                    or meter.accounted_tokens >= meter.max_tokens
                ):
                    print(json.dumps({"event": "cohort.cap_reached"}), flush=True)
                    return
    persist()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path(".lsr/launcher/config.toml"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=SCENARIOS)
    parser.add_argument(
        "--profiles",
        nargs=2,
        choices=["lsr_v1", "lsr_v2", *SESSION_CONDITIONS],
        default=["lsr_v1", "lsr_v2"],
        help="Use single_session multi_session to isolate autonomous Session parallelism.",
    )
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--max-calls", type=int, default=160)
    parser.add_argument("--max-tokens", type=int, default=1400000)
    parser.add_argument(
        "--json-output",
        action="store_true",
        help="Explicitly request provider JSON object mode for both profiles",
    )
    args = parser.parse_args()
    if min(args.repetitions, args.max_calls, args.max_tokens) <= 0:
        parser.error("limits and repetitions must be positive")
    if args.profiles[0] == args.profiles[1]:
        parser.error("choose two different profiles")
    if (args.output / "report.json").exists():
        parser.error("choose a fresh output directory to preserve earlier results")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    try:
        with credentials(args.config) as source:
            if args.json_output:
                source.llm.response_format = "json_object"
            asyncio.run(run(args, source))
    except Exception as error:
        print(
            json.dumps({"event": "evaluation.failed", "error_type": type(error).__name__}),
            flush=True,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
