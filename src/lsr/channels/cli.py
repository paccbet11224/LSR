"""Responsive CLI: reading the next input never waits for a background run."""

import argparse
import asyncio
import json
import logging
import os
import sys

from lsr.app import AgentRuntime
from lsr.channels.dashboard import DashboardSnapshot, TerminalSurface, console_logs
from lsr.config import Settings
from lsr.errors import LSRError
from lsr.models import TERMINAL, IncomingMessage, OutgoingMessage, RunStatus, Session
from lsr.rpc import schemas
from lsr.tools.registry import ToolContext

HELP = """Natural language goes directly to the configured model.
/sessions | /status | /inspect SESSION_ID | /cancel RUN_ID | /resume RUN_ID
/tasks (full task tree) | /artifacts | /demo | /help | /exit
Mock /demo executes a scripted parallel research trace, not real research.
Closing the process checkpoints/interupts active work; restarting recovers safe work.
"""


class CLIChannel:
    def __init__(self, *, dashboard: bool = True):
        self.surface = TerminalSurface()
        self.dashboard = dashboard

    def write(self, value: str):
        self.surface.write(value)

    async def read_windows_console(self) -> str:
        """Read console keys without leaving an uncancellable executor readline on Ctrl-C."""
        import msvcrt

        loop = asyncio.get_running_loop()
        result = loop.create_future()
        characters: list[str] = []
        timer = None
        extended = False
        high_surrogate = ""

        def poll():
            nonlocal timer, extended, high_surrogate
            if result.done():
                return
            dirty = False
            # A large paste must not starve event delivery or the task display.
            for _ in range(256):
                if not msvcrt.kbhit():
                    break
                character = msvcrt.getwch()
                if high_surrogate:
                    if 0xDC00 <= ord(character) <= 0xDFFF:
                        character = (
                            (high_surrogate + character)
                            .encode("utf-16-le", "surrogatepass")
                            .decode("utf-16-le")
                        )
                    else:
                        characters.append("\ufffd")
                        dirty = True
                    high_surrogate = ""
                if 0xD800 <= ord(character) <= 0xDBFF:
                    high_surrogate = character
                    continue
                if extended:
                    extended = False
                    continue
                if character in {"\x00", "\xe0"}:
                    extended = True
                    continue
                if character == "\x03":
                    result.set_exception(KeyboardInterrupt())
                    return
                if character in {"\r", "\n", "\x1a"}:
                    self.surface.update_input("".join(characters))
                    self.surface.end_input("".join(characters))
                    result.set_result("" if character == "\x1a" else "".join(characters) + "\n")
                    return
                if character == "\b":
                    if characters:
                        characters.pop()
                        dirty = True
                else:
                    characters.append(character)
                    # Ignore control keys, including pasted escape sequences.
                    if character.isprintable():
                        dirty = True
                    else:
                        characters.pop()
            if dirty:
                self.surface.update_input("".join(characters))
            timer = loop.call_later(0.02, poll)

        poll()
        try:
            return await result
        finally:
            if timer:
                timer.cancel()

    async def receive(self) -> IncomingMessage | None:
        self.surface.begin_input()
        native = os.name == "nt" and sys.stdin.isatty()
        text = (
            await self.read_windows_console()
            if native
            else await asyncio.to_thread(sys.stdin.readline)
        )
        if not native:
            self.surface.end_input("")
        return IncomingMessage(content=text.strip()) if text else None

    async def send(self, message: OutgoingMessage) -> None:
        self.write(
            f"\n[{message.session_id} / {message.run_id} / {message.status or 'UNKNOWN'} / {message.correlation_id}] "
            f"{message.content}",
        )
        if message.artifact_refs:
            self.write("Artifacts: " + ", ".join(message.artifact_refs))
        if message.child_runs and not self.dashboard:
            self.write("Child runs: " + json.dumps(message.child_runs, ensure_ascii=False))

    async def publish_event(self, event: dict) -> None:
        self.write(f"\n[{event['session_id']} / {event['run_id'] or '-'}] {event['type']}")


async def administration_context(app: AgentRuntime) -> ToolContext:
    rows = await app.store.query(
        "SELECT data FROM sessions WHERE agent_id=? AND status!='ARCHIVED' ORDER BY rowid",
        (app.agent.id,),
    )
    candidates = [Session.model_validate_json(row["data"]) for row in rows]
    admin = next(
        (
            item
            for item in candidates
            if app.agent.default_tool_permissions <= item.tool_permissions
        ),
        None,
    )
    if admin is None and len(candidates) < app.settings.runtime.max_active_sessions:
        admin = await app.create_session(
            "Help the user and coordinate ongoing work", title="Main session", kind="main"
        )
    if admin is None:
        admin = candidates[0]
    return ToolContext(app.agent.id, admin.id, "", "cli", frozenset(admin.tool_permissions))


async def wait_visible_result(app: AgentRuntime, run_id: str):
    while True:
        app.events.changed.clear()
        result = await app.store.run(run_id)
        if result.status in TERMINAL or result.status == RunStatus.SUSPENDED:
            return result
        await app.events.changed.wait()


async def run_cli(options, *, settings: Settings | None = None):
    settings = settings or Settings.load(options.config)
    if options.mock:
        settings.llm.provider = "mock"
    logging.basicConfig(level=settings.logging.level, format="%(message)s")
    channel = CLIChannel(dashboard=not getattr(options, "no_dashboard", False))
    with console_logs(channel.surface):
        await _run_cli(options, settings, channel)


async def _run_cli(options, settings: Settings, channel: CLIChannel):
    async with AgentRuntime(settings) as app:
        if options.demo or options.message:
            run = await app.receive(
                IncomingMessage(
                    content=("DEMO_PARALLEL" if options.demo == "parallel" else "Hello LSR")
                    if options.demo
                    else options.message
                )
            )
            result = await wait_visible_result(app, run.id)
            print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
            await app.acknowledge_output(run.id)
            if result.status != RunStatus.SUCCEEDED:
                raise SystemExit(1)
            if options.demo == "parallel" and (
                len(result.child_runs) != 3
                or any(child["status"] != RunStatus.SUCCEEDED for child in result.child_runs)
            ):
                raise SystemExit(1)
            return
        cursor_rows = await app.store.query("SELECT COALESCE(MAX(sequence),0) AS n FROM events")
        cursor = cursor_rows[0]["n"]
        dashboard_dirty = asyncio.Event()

        async def refresh_dashboard():
            while True:
                # Coalesce bursts of durable events; no timer-driven database polling.
                try:
                    async with asyncio.timeout(0.25 if channel.surface.live else None):
                        await dashboard_dirty.wait()
                except TimeoutError:
                    if channel.surface.snapshot:
                        channel.surface.show(channel.surface.snapshot)  # Terminal resize only.
                    continue
                dashboard_dirty.clear()
                channel.surface.show(await DashboardSnapshot.load(app.store, app.agent.id))
                await asyncio.sleep(0.1)

        async def outputs():
            async def deliver_pending():
                for output in await app.pending_outputs():
                    if output.status is None:
                        output.status = (await app.store.run(output.run_id)).status
                    await channel.send(output)
                    await app.acknowledge_output(output.run_id)

            await deliver_pending()
            async for record in app.events.stream(cursor):
                if record["agent_id"] != app.agent.id:
                    continue
                if channel.dashboard and record["type"].startswith(
                    ("session.", "run.", "llm.request.", "tool.call.", "wait.", "recovery.")
                ):
                    dashboard_dirty.set()
                if record["type"] in {"run.succeeded", "run.failed", "run.cancelled"}:
                    if not channel.dashboard:
                        await channel.publish_event(record)
                    await deliver_pending()
                elif not channel.dashboard and record["type"] in {
                    "session.created",
                    "run.waiting",
                    "run.started",
                    "run.suspended",
                }:
                    await channel.publish_event(record)
                await app.events.flush_logs()

        ctx = await administration_context(app)
        channel.write("LSR — " + settings.llm.provider + " mode\n" + HELP)
        if channel.dashboard:
            channel.surface.show(await DashboardSnapshot.load(app.store, app.agent.id))
        output_task = asyncio.create_task(outputs(), name="lsr-cli-output")
        dashboard_task = (
            asyncio.create_task(refresh_dashboard(), name="lsr-cli-dashboard")
            if channel.dashboard
            else None
        )
        # Administrative commands use a trusted channel principal, never model-supplied identity.
        try:
            while True:
                incoming = await channel.receive()
                if incoming is None or incoming.content == "/exit":
                    break
                if not incoming.content:
                    continue
                text = incoming.content
                try:
                    command, _, argument = text.partition(" ")
                    if command == "/help":
                        channel.write(HELP)
                    elif command == "/tasks":
                        snapshot = await DashboardSnapshot.load(app.store, app.agent.id)
                        channel.write("\n".join(snapshot.render(height=None)))
                    elif command in {"/sessions", "/status"}:
                        channel.write(
                            json.dumps(
                                await app.rpc.session_list(ctx, schemas.SessionList()),
                                ensure_ascii=False,
                                indent=2,
                            )
                        )
                    elif command == "/inspect":
                        channel.write(
                            json.dumps(
                                await app.rpc.session_inspect(
                                    ctx, schemas.Inspect(session_id=argument, include_runs=True)
                                ),
                                ensure_ascii=False,
                                indent=2,
                            )
                        )
                    elif command == "/cancel":
                        channel.write(
                            str(await app.rpc.session_cancel(ctx, schemas.Cancel(run_id=argument)))
                        )
                    elif command == "/resume":
                        channel.write(
                            str(await app.rpc.session_resume(ctx, schemas.RunID(run_id=argument)))
                        )
                    elif command == "/artifacts":
                        channel.write(
                            json.dumps(
                                await app.rpc.artifact_list(ctx, schemas.ArtifactList()),
                                ensure_ascii=False,
                                indent=2,
                            )
                        )
                    else:
                        if command == "/demo":
                            incoming.content = "DEMO_PARALLEL"
                        run = await app.receive(incoming)
                        channel.write(f"queued session={run.session_id} run={run.id}")
                except (LSRError, ValueError) as exc:
                    channel.write(f"Error: {exc}")
        finally:
            tasks = [output_task] + ([dashboard_task] if dashboard_task else [])
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            channel.surface.close()


def main():
    parser = argparse.ArgumentParser(description="LLM-native Session Runtime")
    parser.add_argument("--mock", action="store_true", help="Use the deterministic mock provider")
    parser.add_argument("--config", help="TOML configuration file")
    parser.add_argument("--message", help="Submit one request and wait for its result")
    parser.add_argument("--demo", choices=["direct", "parallel"], help="Run a deterministic demo")
    parser.add_argument(
        "--no-dashboard", action="store_true", help="Use the original event-line display"
    )
    try:
        asyncio.run(run_cli(parser.parse_args()))
    except KeyboardInterrupt:
        print("\nLSR stopped; safe work can recover on restart.")
    except (LSRError, ValueError) as exc:
        parser.exit(1, f"LSR: {exc}\n")
