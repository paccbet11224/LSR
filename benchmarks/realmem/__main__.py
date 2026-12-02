"""Offline demo, input validation, and explicitly capped real-model runs."""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from benchmarks.real_compare import EvaluationProvider, Meter, credentials
from lsr import AgentRuntime, Settings
from lsr.config import StorageConfig
from lsr.providers.mock import MockProvider

from . import PROTOCOL_VERSION
from .demo import fixture, respond
from .export import generation_results
from .method import MODES, ProjectReuse, method_settings
from .protocol import Episode


def write_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


class DurableMeter(Meter):
    def __init__(self, path, max_calls, max_tokens, *, resume=False):
        super().__init__(max_calls, max_tokens)
        self.path = path
        if path.exists():
            if not resume:
                raise ValueError("Existing meter requires --resume")
            saved = json.loads(path.read_text(encoding="utf-8"))
            if (saved["max_calls"], saved["max_tokens"]) != (max_calls, max_tokens):
                raise ValueError("Resume must preserve the original total request/token caps")
            self.requests = saved["requests"]
            self.exhausted = saved["exhausted"]
        self.save()

    def save(self):
        write_json(
            self.path,
            dict(
                max_calls=self.max_calls,
                max_tokens=self.max_tokens,
                requests=self.requests,
                exhausted=self.exhausted,
            ),
        )

    def reserve(self, request, sample_id, body):
        try:
            return super().reserve(request, sample_id, body)
        finally:
            # Reserve before sending HTTP. Unknown/crashed requests retain their reservation.
            self.save()


class CappedProvider(EvaluationProvider):
    async def after_http(self, response):
        try:
            await super().after_http(response)
        finally:
            self.meter.save()


async def execute(args, source, episode, provider_factory):
    settings = method_settings(source)
    settings.storage = StorageConfig(
        database_path=args.output / "state.sqlite3",
        workspace_path=args.output / "workspaces",
        artifact_path=args.output / "artifacts",
    )
    started = time.monotonic()
    runtime = AgentRuntime(settings, provider=provider_factory(settings))
    # Recovery may dispatch pending work during __aenter__. Validate the stored
    # experiment binding before allowing any resumed inference.
    runtime.coordinator.closing = True
    async with runtime as app:
        method = ProjectReuse(app, episode, mode=args.mode)
        await method.initialize()
        app.coordinator.closing = False
        await app.coordinator.dispatch()
        error = None
        try:
            report = await method.run()
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            report = await method.report()
        report.update(
            evidence_type="scripted_mock_only" if args.demo else "real_model_ungraded",
            error=error,
            invocation_seconds=time.monotonic() - started,
            latency_note="Includes routing, memory updates and answers for this invocation; resumed invocation is not full-episode latency.",
        )
        events, cursor = [], 0
        while batch := await app.events.read(cursor):
            cursor = batch[-1]["sequence"]
            events.extend(batch)
        (args.output / "trace.jsonl").write_text(
            "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8"
        )
        write_json(args.output / "report.json", report)
        try:
            write_json(args.output / "generation_results.json", generation_results(report, episode))
        except ValueError as exc:
            report["export_error"] = str(exc)
            write_json(args.output / "report.json", report)
            error = error or str(exc)
        print(
            json.dumps(
                dict(
                    complete=report["complete"],
                    mode=args.mode,
                    evidence_type=report["evidence_type"],
                    reuse_count=report["reuse_count"],
                    usage=report["usage"],
                    error=error,
                    report=str((args.output / "report.json").resolve()),
                ),
                ensure_ascii=False,
            )
        )
        return 1 if error else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["validate", "run"])
    parser.add_argument("--input", type=Path)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--mode", choices=MODES, default="project_reuse")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--max-tokens", type=int)
    args = parser.parse_args()
    if args.demo == bool(args.input):
        parser.error("Choose exactly one of --demo and --input")
    episode = Episode.from_dict(fixture()) if args.demo else Episode.load(args.input)
    if args.command == "validate":
        print(
            json.dumps(
                dict(
                    protocol=PROTOCOL_VERSION,
                    episode_sha256=episode.digest,
                    sessions=sum(e.kind == "observe" for e in episode.events),
                    queries=sum(e.kind == "query" for e in episode.events),
                    model_requests=0,
                )
            )
        )
        return 0
    if args.output is None:
        parser.error("run requires --output")
    if not args.demo and (
        not args.real
        or not args.config
        or not args.max_calls
        or not args.max_tokens
        or min(args.max_calls, args.max_tokens) <= 0
    ):
        parser.error("Real input requires --real, --config and positive --max-calls/--max-tokens")
    if args.demo and (args.real or args.config or args.max_calls or args.max_tokens):
        parser.error("Demo never uses provider credentials or a real-model budget")
    if args.output.exists() and any(args.output.iterdir()) and not args.resume:
        parser.error("Output is not empty; choose a fresh directory or --resume")
    if args.resume and not (args.output / "state.sqlite3").is_file():
        parser.error("--resume requires an existing experiment database")
    if args.resume and args.real and not (args.output / "meter.json").is_file():
        parser.error("Cannot resume real work without its durable meter")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.demo:
        return asyncio.run(
            execute(args, Settings(), episode, lambda _: MockProvider(responder=respond))
        )
    with credentials(args.config) as source:
        meter = DurableMeter(
            args.output / "meter.json", args.max_calls, args.max_tokens, resume=args.resume
        )
        return asyncio.run(
            execute(
                args,
                source,
                episode,
                lambda settings: CappedProvider(settings.llm, meter, episode.digest),
            )
        )


if __name__ == "__main__":
    sys.exit(main())
