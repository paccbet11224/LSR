"""Runnable batch + dependency + artifact demonstration with deterministic Mock decisions."""

import asyncio
import json
from pathlib import Path

from lsr import AgentRuntime, Settings
from lsr.config import StorageConfig
from lsr.models import LLMResponse, ToolCall
from lsr.providers.mock import MockProvider


def invoke(tool_name, **arguments):
    return LLMResponse(tool_calls=[ToolCall(name=tool_name, arguments=arguments)])


def respond(request):
    last = max(i for i, m in enumerate(request.messages) if m["role"] == "user")
    results = [json.loads(m["content"]) for m in request.messages[last:] if m["role"] == "tool"]
    objective = request.metadata["objective"]
    if objective == "V2 batch demonstration":
        if not results:
            return invoke(
                "session_spawn_batch",
                items=[
                    {"client_ref": "prepare", "objective": "Prepare schema"},
                    {
                        "client_ref": "implement",
                        "objective": "Use schema",
                        "depends_on": ["prepare"],
                    },
                    {"client_ref": "review", "objective": "Independent review"},
                ],
            )
        if len(results) == 1 and results[0]["ok"]:
            return invoke(
                "session_wait", run_ids=[item["run_id"] for item in results[0]["data"]["items"]]
            )
        return LLMResponse(
            content="Mock batch and dependency demonstration completed; inspect structured child states and artifacts."
        )
    if not results:
        return invoke(
            "artifact_write",
            name="result.txt",
            content={"objective": objective, "evidence": "deterministic fixture"},
        )
    return LLMResponse(content="Completed: " + objective)


async def main():
    config = Settings(profile="lsr_v2")
    root = Path(".lsr/v2-batch-demo")
    config.storage = StorageConfig(
        database_path=root / "state.sqlite3",
        workspace_path=root / "workspaces",
        artifact_path=root / "artifacts",
    )
    async with AgentRuntime(config, provider=MockProvider(responder=respond)) as runtime:
        run = await runtime.task_api.submit("V2 batch demonstration")
        await runtime.task_api.wait(run.id, timeout=10)
        result = await runtime.task_api.export(
            run.id, Path("reports/v2-batch-result.json"), Path("reports/v2-batch-trace.jsonl")
        )
        print(
            json.dumps(
                {
                    "status": result["status"],
                    "runs": len(result["runs"]),
                    "artifacts": len(result["artifacts"]),
                }
            )
        )
        if not result["succeeded"]:
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
