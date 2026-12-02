"""Pin and validate upstream public contracts; never inspect task solutions."""

import platform
import shutil
import subprocess
import sys
from pathlib import Path

from . import PINNED_COMMIT, REPOSITORY
from .common import file_hash, read_json, source_identity, write_json
from .profiles import ABLATIONS, PROFILES, SESSION_PROFILES, resolve


def prepare(checkout, output, commit=PINNED_COMMIT):
    checkout, output = Path(checkout).resolve(), Path(output)
    if commit != PINNED_COMMIT:
        raise ValueError("This protocol bridge is validated only against the pinned commit")
    for name in [
        "README.md",
        "catalog/standard274.yaml",
        "catalog/standard274.release-v1.lock.json",
        "tools/run_benchmark.py",
        "tools/harness_runtime.py",
        "docs/EVALUATION_AND_SCORING.md",
    ]:
        if not (checkout / name).is_file():
            raise ValueError(f"Missing upstream contract: {name}")
    lock = read_json(checkout / "catalog/standard274.release-v1.lock.json")
    # Official complete-package identity verification includes all active tasks; prints hashes only.
    command = [
        sys.executable,
        str(checkout / "tools/task_maintenance/verify_task_set_lock.py"),
        "--task-set",
        "standard274",
        "--lock",
        str(checkout / "catalog/standard274.release-v1.lock.json"),
        "--suite-root",
        str(checkout),
    ]
    verify = subprocess.run(command, capture_output=True, text=True, timeout=180)
    (output / "reports").mkdir(parents=True, exist_ok=True)
    (output / "reports/upstream-lock-verification.txt").write_text(
        verify.stdout + verify.stderr, encoding="utf-8"
    )
    if verify.returncode:
        raise ValueError("Official task-set lock verification failed; see evidence log")
    manifest = {
        "benchmark_repository": REPOSITORY,
        "benchmark_commit": commit,
        "benchmark_release": "standard274 release-v1 lock",
        "task_suite": "standard274",
        "task_set_lock_hash": file_hash(checkout / "catalog/standard274.release-v1.lock.json"),
        "task_ids": sorted(lock["tasks"]),
        "grading_protocol_version": "case schema 2, oracle contract + safety/mutation gates",
        "runner_version": file_hash(checkout / "tools/run_benchmark.py"),
        "environment_image_digest": None,
        "checkout": str(checkout),
        "verified_complete_packages": verify.returncode == 0,
        "license": "No top-level LICENSE in pinned checkout; retain upstream terms; no task redistribution",
        "lsr_commit": None,
        "lsr_source_hash": source_identity(Path.cwd()),
    }
    version_path = output / "benchmark_version.json"
    if version_path.exists():
        previous = read_json(version_path)
        for key in ["benchmark_commit", "task_set_lock_hash", "runner_version"]:
            if previous[key] != manifest[key]:
                raise ValueError("Different upstream identity requires a new output directory")
    write_json(version_path, manifest)
    for profile in [*PROFILES, *ABLATIONS, *SESSION_PROFILES]:
        write_json(output / "profiles" / f"{profile}.json", resolve(profile))
    state = validate(checkout, output)
    return {"benchmark": manifest, "environment": state}


def validate(checkout, output):
    docker = shutil.which("docker")
    docker_version = None
    if docker:
        probe = subprocess.run(
            [docker, "version", "--format", "{{.Server.Version}}"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        docker_version = probe.stdout.strip() if probe.returncode == 0 else None
    state = {
        "python": sys.version,
        "platform": platform.platform(),
        "runtime_version": "0.2.1",
        "docker_cli": docker,
        "docker_server": docker_version,
        "model_trials_executed": False,
        "official_grading_executed": False,
        "environment_image_digest": None,
        "linux_tool_sandbox_verified": False,
        "benchmark_workers": 1,
        "limitations": [
            "Current workspace has no usable Git metadata; source hash replaces commit identity",
            "Linux OCI and fail-closed Landlock/seccomp require validation on Docker host",
            "No actual model evaluation authorized by example budget",
        ],
    }
    write_json(Path(output) / "environment_manifest.json", state)
    return state
