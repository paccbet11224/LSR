"""Bind authorized host-side settings to already validated immutable Linux images."""

import argparse
import json
import subprocess
from pathlib import Path

from benchmarks.harness_bench.common import read_json, source_identity, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, default=Path("/mnt/d/LSR/evaluation-linux"))
    parser.add_argument("--output", type=Path, default=Path("evaluation-real"))
    parser.add_argument(
        "--pipeline", type=Path, default=Path("validation/oci-grader-001/validation.json")
    )
    parser.add_argument("--sandbox", type=Path)
    parser.add_argument("--budget", type=Path)
    args = parser.parse_args()
    budget = read_json(args.budget or args.evidence / "budget.authorized.json")
    sandbox = read_json(args.sandbox or args.evidence / "preflight/sandbox-lsr-image.json")
    pipeline = read_json(args.pipeline)
    if not sandbox["passed"] or not pipeline["passed"]:
        raise SystemExit("Linux sandbox and official OCI/grader validation must both pass")
    image = json.loads(
        subprocess.check_output(["docker", "image", "inspect", budget["harness_image"]])
    )[0]
    current = source_identity(Path.cwd())
    if image["Config"]["Labels"].get("org.lsr.source-sha256") != current:
        raise SystemExit("Image source label differs from frozen Linux controller source")
    env = read_json(args.output / "environment_manifest.json")
    env.update(
        linux_tool_sandbox_verified=True,
        official_grading_executed=True,
        official_grading_validation_kind="synthetic_provider_on_official_development_tasks",
        environment_image_digest=image["Id"],
        lsr_source_hash=current,
        limitations=[
            "Rootful Docker/runc is classified transitional by upstream; agent remains non-root with dropped capabilities and Landlock/seccomp task subprocesses",
            "Provider backend revision is not exposed; model alias and endpoint are frozen, not hidden weights",
            "Provider tariff is not published through available interfaces; actual cost remains null; planning rate is explicitly unverified",
            "WSL ext4 storage is on D:; pre-existing RathFlow services remain running",
        ],
    )
    write_json(args.output / "environment_manifest.json", env)
    write_json(args.output / "budget.authorized.json", budget)
    write_json(
        args.output / "provider_service.json", read_json(args.evidence / "provider-service.json")
    )
    write_json(args.output / "authorization.json", read_json(args.evidence / "authorization.json"))
    write_json(args.output / "sandbox_validation.json", sandbox)
    write_json(args.output / "pipeline_validation.json", pipeline)
    print(
        json.dumps(
            {
                "ready_for_real_development_smoke": True,
                "image": image["Id"],
                "source_hash": current,
                "paid_model_calls_so_far": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
