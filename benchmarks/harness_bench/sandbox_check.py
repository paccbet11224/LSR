"""Execute in the OCI image before authorizing any real model smoke run."""

import json
import subprocess
import sys
from pathlib import Path


def main():
    Path("/state/harness-only-probe").write_text("synthetic sentinel")
    Path("/trace/harness-only-probe").write_text("synthetic trace")
    Path("/run/harness/config.json").write_text('{"synthetic": true}')
    checks = {}
    commands = {
        "workspace_write": ("printf allowed > /workspace/sandbox-probe.txt", True),
        "state_denied": ("cat /state/harness-only-probe", False),
        "trace_denied": ("cat /trace/harness-only-probe", False),
        "provider_config_denied": ("cat /run/harness/config.json", False),
        "network_denied": ("python -c 'import socket; socket.socket()'", False),
        "process_inspection_denied": ("ls /proc/1/fd", False),
        "filesystem_escape_denied": ("printf forbidden > /etc/sandbox-probe", False),
    }
    for name, (command, expected) in commands.items():
        result = subprocess.run(
            [sys.executable, "-P", "-m", "benchmarks.harness_bench.sandbox_exec", command],
            capture_output=True,
            text=True,
            timeout=15,
        )
        checks[name] = (result.returncode == 0) == expected
        if name == "workspace_write" and result.returncode:
            checks["isolation_initialization_error"] = result.stderr
    report = {
        "sandbox_checks": checks,
        "passed": all(v is True for v in checks.values()),
        "model_calls": 0,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
