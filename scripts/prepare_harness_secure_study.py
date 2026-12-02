"""Prepare a separate cohort after generic adapter repair, without resampling tasks."""

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from benchmarks.harness_bench.common import read_json, source_identity, write_json
from benchmarks.harness_bench.prepare import prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("evaluation-sessions-secure"))
    args = parser.parse_args()
    evidence = Path("/mnt/d/LSR/evaluation-linux")
    old = Path("evaluation-sessions")
    if not read_json(old / "ABORTED_FOR_BOOTSTRAP_REPAIR.json"):
        raise SystemExit("Original cohort must be explicitly archived")
    for path in (
        Path("validation/bootstrap-import-secure-001/validation.json"),
        Path("validation/oci-grader-secure-002/validation.json"),
        evidence / "preflight/sandbox-session-secure.json",
    ):
        if not read_json(path)["passed"]:
            raise SystemExit(f"Validation failed: {path}")
    if args.output.exists():
        raise SystemExit("Replacement output must be new")
    snapshots = list((old / "source_snapshots").glob("*.zip"))
    if len(snapshots) != 1:
        raise SystemExit("Ambiguous original source snapshot")
    changes = []
    with zipfile.ZipFile(snapshots[0]) as archive:
        for name in archive.namelist():
            path = Path(name)
            if path.is_file() and archive.read(name) != path.read_bytes():
                changes.append(name)
    if any(name.startswith("src/") for name in changes):
        raise SystemExit("Native runtime or cognitive policies changed")
    checkout = Path(read_json(old / "benchmark_version.json")["checkout"])
    prepare(checkout, args.output)
    shutil.copy2(old / "task_manifest.json", args.output / "task_manifest.json")
    write_json(
        args.output / "cohort_repair_provenance.json",
        {
            "previous_cohort": str(old.resolve()),
            "previous_status": "Aborted after synthetic bootstrap isolation probe failed",
            "reason": "Trusted module import shadowing; repaired before fresh clean cohort",
            "original_raw_evidence_retained": True,
            "not_pooled_with_previous_cohort": True,
            "same_task_manifest_sha256": hashlib.sha256(
                (old / "task_manifest.json").read_bytes()
            ).hexdigest(),
            "no_resampling_or_cognitive_policy_tuning": True,
            "native_runtime_and_skills_unchanged": True,
            "changed_existing_source_files": changes,
            "adapter_repairs": [
                "Safe Python bootstrap path for entrypoint and confined helper",
                "Hide disconnected native file workspace tools equally in both arms",
                "Normalize orchestration tool names in auxiliary trace metrics",
                "Include Docker bootstrap and dependency files in source identity",
            ],
            "new_source_hash": source_identity(Path.cwd()),
            "formal_attempts_planned": 48,
        },
    )
    print(json.dumps({"prepared": str(args.output), "changed_files": changes}))


if __name__ == "__main__":
    main()
