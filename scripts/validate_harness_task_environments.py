"""Run public environment verifiers through the same restricted task subprocess."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.checkout.resolve() / "tools"))
    from task_environment_runtime import load_task_environment

    manifest = json.loads(args.manifest.read_text())
    rows = []
    for task in [*manifest["tasks"], *manifest["development_tasks"]]:
        package = args.checkout.resolve() / "tasks" / task["task_id"]
        meta = yaml.safe_load((package / "task.yaml").read_text())
        spec = load_task_environment(package, meta)
        verifier_name = spec.verifier
        if not verifier_name:
            rows.append(
                {
                    "task_id": task["task_id"],
                    "passed": not bool(meta["environment"].get("required_tools")),
                    "status": "no task-specific verifier declared; common image ABI tested separately",
                }
            )
            continue
        verifier = spec.environment_dir / verifier_name
        command = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--user",
            "1000:1000",
            "--cpus",
            "2",
            "--memory",
            "4g",
            "--pids-limit",
            "512",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
            "--tmpfs",
            "/workspace:rw,uid=1000,gid=1000",
            "--mount",
            f"type=bind,src={verifier},dst=/workspace/verify.py,readonly",
            "--entrypoint",
            "python",
            args.image,
            "-m",
            "benchmarks.harness_bench.sandbox_exec",
            "python /workspace/verify.py",
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        rows.append(
            {
                "task_id": task["task_id"],
                "passed": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        )
    report = {
        "verifiers": len(rows),
        "task_specific_verifiers_executed": sum("status" not in row for row in rows),
        "passed": all(r["passed"] for r in rows),
        "tasks": rows,
        "paid_calls": 0,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "verifiers": len(rows),
                "passed": report["passed"],
                "failures": [r["task_id"] for r in rows if not r["passed"]],
            }
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
