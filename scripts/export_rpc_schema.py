"""Export the actual input/output contracts and operational semantics for every tool."""

import json
from pathlib import Path

from lsr import AgentRuntime


def main():
    runtime = AgentRuntime()
    schemas = {
        name: {
            "external_name": tool.external_name,
            "description": tool.description,
            "input": tool.input_model.model_json_schema(),
            "output": tool.output_model.model_json_schema(),
            "permissions": sorted(tool.permissions),
            "side_effect_class": tool.side_effect,
            "concurrency_safe": tool.concurrency_safe,
            "timeout_seconds": tool.timeout,
            "releases_capacity": tool.releases_capacity,
        }
        for name, tool in runtime.registry.tools.items()
    }
    destination = Path(__file__).resolve().parents[1] / "docs" / "rpc-schema.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(schemas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Exported {len(schemas)} tool contracts to {destination}")


if __name__ == "__main__":
    main()
