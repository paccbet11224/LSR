"""Thin LSR root-task mapping. No planner, task routing, oracle or answer injection."""

import time
from pathlib import Path

from lsr import AgentRuntime

from .common import write_json
from .environment import TrialTools, export_workspace


async def execute(instruction, settings, workspace, output, provider=None, *, terminal=False):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    root = None
    async with AgentRuntime(settings, provider=provider) as app:
        TrialTools(workspace, terminal=terminal).register(app)
        root = await app.task_api.submit(instruction)
        result = await app.task_api.wait(root.id, timeout=settings.budget.timeout_seconds)
        incomplete = not result["completed"]
        timed_out = incomplete and time.monotonic() - started >= settings.budget.timeout_seconds
        if incomplete:
            await app.task_api.cancel(root.id)
        result = await app.task_api.export(
            root.id, output / "lsr-result.json", output / "lsr-trace.jsonl"
        )
        result["errors"] = [run["error"] for run in result["runs"] if run.get("error")]
        result["timed_out"] = timed_out or any(e.get("code") == "timeout" for e in result["errors"])
        # Includes descendant completion and final artifact export in the measured interval.
        export_workspace(workspace, output / "workspace-artifacts.json")
        result["end_to_end_latency"] = time.monotonic() - started
        result["agent_id"] = (await app.store.session(root.session_id)).agent_id
        result["memory_namespace"] = (
            await app.store.query("SELECT data FROM agents WHERE id=?", (result["agent_id"],))
        )[0]["data"]
        # Never export the complete agent record into the model's task workspace.
        import json

        result["memory_namespace"] = json.loads(result["memory_namespace"])["memory_namespace"]
        write_json(output / "lsr-result.json", result)
        return result
