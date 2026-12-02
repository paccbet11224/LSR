"""Stop only the explicitly superseded controller and its mounted task containers."""

import argparse
import json
import os
import signal
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--runner-pid", type=int, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    process = Path(f"/proc/{args.runner_pid}/cmdline")
    if process.exists():
        command = process.read_bytes().replace(b"\0", b" ").decode()
        if "benchmarks.harness_bench run" not in command or "--profiles lsr_v1,lsr_v2" not in command:
            raise SystemExit("Process no longer matches superseded experiment")
        os.kill(args.runner_pid, signal.SIGTERM)
        try:
            os.kill(args.runner_pid, signal.SIGCONT)
        except ProcessLookupError:
            pass
    identifiers = subprocess.check_output(["docker", "ps", "-q"], text=True).split()
    stopped = []
    for identifier in identifiers:
        details = json.loads(subprocess.check_output(["docker", "inspect", identifier]))[0]
        workspaces = [Path(m["Source"]) for m in details.get("Mounts", []) if m.get("Destination") == "/workspace"]
        if not any(p.is_relative_to(root / "trials") for p in workspaces) or not any(m.get("Destination") == "/state" for m in details.get("Mounts", [])):
            continue
        workspace = workspaces[0]
        trial = next(p for p in workspace.parents if (p / "configuration.json").is_file())
        backup = trial / "interrupted-state"
        backup.mkdir(exist_ok=True)
        paused = subprocess.run(["docker", "pause", identifier], check=False, capture_output=True)
        if paused.returncode:
            continue  # Controller may already have removed a completed agent.
        try:
            subprocess.run(["docker", "cp", f"{identifier}:/state/.", str(backup)], check=True, capture_output=True)
        finally:
            subprocess.run(["docker", "unpause", identifier], check=False, capture_output=True)
            subprocess.run(["docker", "stop", "--time", "5", identifier], check=False, capture_output=True)
        stopped.append({"container": details["Name"], "trial": str(trial), "preserved_state": str(backup)})
    report = {"reason": "User changed the comparison to single-session vs multi-session; V1/V2 study cancelled", "stopped_containers": stopped, "no_more_trials_authorized_for_this_protocol": True}
    (root / "CANCELLED_BY_USER.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
