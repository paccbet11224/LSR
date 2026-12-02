"""Trusted-host bridge to the pinned upstream, without modifying its source tree."""

import importlib
import json
import sys
import time
from pathlib import Path

from .common import read_json, write_json


def load(checkout):
    checkout = Path(checkout).resolve()
    for directory in [checkout / "src", checkout / "tools"]:
        sys.path.insert(0, str(directory))
    module = importlib.import_module("run_benchmark")
    if Path(module.__file__).resolve() != checkout / "tools/run_benchmark.py":
        raise RuntimeError("A different upstream runner is already imported")
    return module


def install(runner, settings, *, image, cap_tokens, cap_cost, maximum_rate):
    """Register the existing OCI contract and wrap timing, not task cognition or grading."""
    hr = importlib.import_module("harness_runtime")
    spec = hr.HarnessSpec(
        "lsr", "0.2.1", image, "chat_completions", "config.json", None, trace_complete=False
    )
    hr.SPECS["lsr"] = spec
    original_render = runner.render_harness_config

    def render(spec, **kwargs):
        if spec.harness_id != "lsr":
            return original_render(spec, **kwargs)
        config = settings.model_copy(deep=True)
        config.llm.provider = "openai"
        config.llm.base_url = kwargs["base_url"]
        config.llm.model = kwargs["model"]
        config.llm.temperature = kwargs["temperature"]
        config.runtime.output_tokens = kwargs["max_tokens"]
        return json.dumps(
            {
                "settings": config.model_dump(mode="json"),
                "max_total_tokens": cap_tokens,
                "max_total_cost": cap_cost,
                "maximum_rate": maximum_rate,
            }
        )

    runner.render_harness_config = render
    original_grader = runner.run_grader

    def grader(**kwargs):
        start = time.monotonic()
        try:
            return original_grader(**kwargs)
        finally:
            write_json(
                kwargs["workspace"].parent / "grading-timing.json",
                {"grading_latency": time.monotonic() - start},
            )

    runner.run_grader = grader
    original_round = runner.run_contract_round

    def round_(**kwargs):
        start = time.monotonic()
        try:
            return original_round(**kwargs)
        finally:
            write_json(
                kwargs["workspace"].parent / "agent-container-timing.json",
                {"agent_container_latency": time.monotonic() - start},
            )

    runner.run_contract_round = round_


def main():
    config_path = Path(sys.argv[1])
    data = read_json(config_path)
    from lsr import Settings

    runner = load(data["checkout"])
    install(
        runner,
        Settings.model_validate(data["settings"]),
        image=data["image"],
        cap_tokens=data["max_total_tokens"],
        cap_cost=data.get("max_total_cost"),
        maximum_rate=data.get("maximum_rate"),
    )
    sys.argv = [str(Path(runner.__file__)), *data["upstream_args"]]
    runner.main()


if __name__ == "__main__":
    main()
