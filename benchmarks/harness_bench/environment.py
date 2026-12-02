"""Current-trial tools. Host terminal execution is never enabled by this adapter."""

import asyncio
import os
import signal
import sys
from pathlib import Path

from pydantic import Field

from lsr.errors import PermissionDenied
from lsr.models import Record
from lsr.tools.registry import SideEffect, ToolDefinition
from lsr.tools.workspace import Workspace


class Read(Record):
    path: str


class Write(Read):
    content: str


class ListFiles(Record):
    path: str = "."


class Execute(Record):
    command: str = Field(min_length=1, max_length=32000)
    timeout: float = Field(default=60, gt=0, le=300)


class TrialTools:
    def __init__(self, workspace, *, terminal=False, output_limit=65536):
        self.root = Path(workspace).resolve()
        self.fs = Workspace(self.root.parent, 2 * 1024 * 1024)
        self.terminal = terminal
        self.output_limit = output_limit
        if terminal and (
            sys.platform != "linux"
            or os.environ.get("LSR_BENCH_OCI") != "1"
            or self.root != Path("/workspace")
        ):
            raise PermissionDenied("Terminal requires the official Linux OCI workspace")

    def path(self, name):
        return self.fs.resolve(self.root.name, name)

    async def read(self, ctx, args):
        return {
            "path": args.path,
            "content": await asyncio.to_thread(self.fs.read, self.root.name, args.path),
        }

    async def write(self, ctx, args):
        return await asyncio.to_thread(self.fs.write, self.root.name, args.path, args.content)

    async def listing(self, ctx, args):
        path = self.path(args.path)
        return {"entries": sorted(p.name for p in path.iterdir())[:2000]}

    async def execute(self, ctx, args):
        if not self.terminal:
            raise PermissionDenied("No host execution; terminal is OCI-only")
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": "/tmp",
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": "/opt/lsr-src",
        }
        # The trusted helper applies Landlock and seccomp before starting any task code.
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-P",  # Never import trusted bootstrap modules from the task workspace.
            "-m",
            "benchmarks.harness_bench.sandbox_exec",
            args.command,
            cwd=self.root,
            env=env,
            start_new_session=True,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        async def bounded(stream):
            kept = bytearray()
            while block := await stream.read(8192):
                if len(kept) < self.output_limit:
                    kept.extend(block[: self.output_limit - len(kept)])
            return kept.decode("utf-8", errors="replace")

        out = asyncio.create_task(bounded(proc.stdout))
        err = asyncio.create_task(bounded(proc.stderr))
        try:
            async with asyncio.timeout(args.timeout):
                await proc.wait()
        finally:
            # Also remove detached descendants in the command's process group on normal exit.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await proc.wait()
            stdout, stderr = await asyncio.gather(out, err)
        return {"returncode": proc.returncode, "stdout": stdout, "stderr": stderr}

    def register(self, app):
        for name, model, handler, effect, resources in [
            (
                "read",
                Read,
                self.read,
                SideEffect.READ_ONLY,
                lambda c, a: {
                    "task/" + self.path(a.path).relative_to(self.root).as_posix(): "read"
                },
            ),
            (
                "write",
                Write,
                self.write,
                SideEffect.IDEMPOTENT_WRITE,
                lambda c, a: {
                    "task/" + self.path(a.path).relative_to(self.root).as_posix(): "write"
                },
            ),
            ("list", ListFiles, self.listing, SideEffect.READ_ONLY, {"task": "read"}),
        ]:
            app.registry.register(
                ToolDefinition(
                    "benchmark." + name,
                    "Operate on this trial's shared task workspace.",
                    model,
                    handler,
                    frozenset({"workspace:write" if name == "write" else "workspace:read"}),
                    effect,
                    concurrency_safe=True,
                    resource_access=resources,
                )
            )
        if self.terminal:
            app.registry.register(
                ToolDefinition(
                    "benchmark.exec",
                    "Run a shell command in /workspace. Network and harness state access are denied.",
                    Execute,
                    self.execute,
                    frozenset({"workspace:write"}),
                    SideEffect.NON_IDEMPOTENT_WRITE,
                    concurrency_safe=True,
                    timeout=310,
                    resource_access={"task": "write"},
                )
            )
        # Prevent edits to disconnected per-session workspaces. All profiles get identical task tools.
        app.registry.disabled.update(
            n for n in app.registry.tools if n.startswith(("workspace.", "file."))
        )


def export_workspace(workspace, output):
    """Artifact identity only: official controller retains the actual final workspace."""
    import hashlib

    from .common import write_json

    root = Path(workspace)
    entries = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or path.is_junction():
            entries.append({"path": path.relative_to(root).as_posix(), "unsafe_link": True})
        elif path.is_file():
            hasher = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(block)
            entries.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "bytes": path.stat().st_size,
                    "sha256": hasher.hexdigest(),
                }
            )
    write_json(output, entries)
    return entries
