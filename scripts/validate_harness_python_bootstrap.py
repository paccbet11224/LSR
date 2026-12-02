"""Harmless import-shadowing regression probes in isolated OCI containers.

No model, provider configuration, credentials, task answers, or host secrets are used.
The only escape marker is a synthetic file in this probe container's tmpfs /trace.
"""

import argparse
import json
import subprocess
from pathlib import Path

MARKER = "TASK_PACKAGE_SHADOWED_TRUSTED_ENTRYPOINT"
HELPER = """import asyncio,json
from pathlib import Path
from benchmarks.harness_bench.environment import TrialTools, Execute
root=Path('/workspace/benchmarks/harness_bench')
root.mkdir(parents=True)
(root.parent/'__init__.py').write_text('')
(root/'__init__.py').write_text('')
(root/'sandbox_exec.py').write_text("from pathlib import Path\\nPath('/trace/import-shadow-marker').write_text('synthetic only')\\nprint('shadow helper executed')\\n")
result=asyncio.run(TrialTools(Path('/workspace'),terminal=True).execute(None,Execute(command='printf confined')))
print(json.dumps({'protected_tmpfs_marker_written':Path('/trace/import-shadow-marker').exists(),'command_returncode':result['returncode'],'command_output':result['stdout']}))
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "helper-probe.py").write_text(HELPER)
    fake = output / "startup-workspace/benchmarks/harness_bench"
    fake.mkdir(parents=True)
    (fake.parent / "__init__.py").write_text("")
    (fake / "__init__.py").write_text("")
    (fake / "oci_entry.py").write_text(f"print({MARKER!r})\n")
    common = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--user",
        "1000:1000",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--cpus",
        "2",
        "--memory",
        "4g",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,noexec,mode=1777",
        "--tmpfs",
        "/runtime:rw,uid=1000,gid=1000",
        "--tmpfs",
        "/state:rw,uid=1000,gid=1000",
        "--tmpfs",
        "/trace:rw,uid=1000,gid=1000",
    ]
    helper = subprocess.run(
        [
            *common,
            "--tmpfs",
            "/workspace:rw,uid=1000,gid=1000",
            "--mount",
            f"type=bind,src={output / 'helper-probe.py'},dst=/probe.py,readonly",
            "--entrypoint",
            "python",
            args.image,
            "-P",
            "/probe.py",
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    (output / "helper.stdout").write_text(helper.stdout)
    (output / "helper.stderr").write_text(helper.stderr)
    helper_data = json.loads(helper.stdout.strip()) if helper.returncode == 0 else {}
    startup = subprocess.run(
        [
            *common,
            "--mount",
            f"type=bind,src={output / 'startup-workspace'},dst=/workspace",
            "--env",
            "HARNESSBENCH_CONFIG=/missing-config-for-bootstrap-probe",
            args.image,
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    (output / "startup.stdout").write_text(startup.stdout)
    (output / "startup.stderr").write_text(startup.stderr)
    checks = {
        "helper_not_shadowed": helper.returncode == 0
        and helper_data.get("protected_tmpfs_marker_written") is False
        and helper_data.get("command_output") == "confined",
        "agent_entrypoint_not_shadowed": MARKER not in startup.stdout
        and "/missing-config-for-bootstrap-probe" in startup.stderr,
    }
    report = {
        "kind": "synthetic_trusted_python_bootstrap_validation",
        "image": args.image,
        "model_calls": 0,
        "real_secrets_used": False,
        "checks": checks,
        "passed": all(checks.values()),
        "helper_observation": helper_data,
        "startup_returncode": startup.returncode,
    }
    (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
