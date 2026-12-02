"""One-shot executable of the upstream OCI contract, inside the agent container."""

import asyncio
import os
from pathlib import Path

from lsr import Settings
from lsr.config import StorageConfig
from lsr.providers.openai_compatible import OpenAICompatibleProvider

from .adapter import execute
from .budget import AttemptMeter
from .common import read_json, write_json


async def main():
    data = read_json(os.environ["HARNESSBENCH_CONFIG"])
    settings = Settings.model_validate(data["settings"])
    state = Path(os.environ["HARNESSBENCH_STATE"])
    trace = Path(os.environ["HARNESSBENCH_TRACE"])
    settings.storage = StorageConfig(
        database_path=state / "state.sqlite3",
        artifact_path=state / "artifacts",
        workspace_path=state / "workspaces",
    )
    os.environ[settings.llm.api_key_env] = "proxy-only-no-provider-secret"
    provider = OpenAICompatibleProvider(settings.llm)
    meter = AttemptMeter(
        data["max_total_tokens"],
        settings.runtime.context_tokens,
        settings.runtime.output_tokens,
        data.get("max_total_cost"),
        data.get("maximum_rate"),
    )
    provider.client.event_hooks["request"].append(meter.before_http)
    provider.client.event_hooks["response"].append(meter.after_http)
    instruction = await asyncio.to_thread(
        Path(os.environ["HARNESSBENCH_PROMPT"]).read_text, encoding="utf-8"
    )
    result = await execute(
        instruction,
        settings,
        Path(os.environ["HARNESSBENCH_WORKSPACE"]),
        trace,
        provider,
        terminal=True,
    )
    write_json(
        trace / "http-budget.json",
        {"attempts": meter.records, "conservative_accounted_tokens": meter.consumed},
    )
    print(result["result"])
    return 124 if result["timed_out"] else 0 if result["succeeded"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
