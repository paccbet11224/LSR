"""Check packaged runtime assets and the unchanged V1 source snapshot."""

import hashlib
import json
import tarfile
import tomllib
import zipfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    wheel = root / f"dist/v2/llm_session_runtime-{version}-py3-none-any.whl"
    source = root / f"dist/v2/llm_session_runtime-{version}.tar.gz"
    members = [
        "lsr/providers/gateway.py",
        "lsr/headless.py",
        "lsr/profiles.py",
        "lsr/dependencies.py",
        "lsr/tracing.py",
        "lsr/skills/builtin/parallelism/SKILL.md",
        "lsr/storage/migrations/003_v2.sql",
    ]
    extracted = root / f".lsr/v2-wheelcheck-{version}"
    extracted.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        assert all(name in names for name in members)
        assert all(
            (extracted / name).resolve().is_relative_to(extracted.resolve()) for name in names
        )
        archive.extractall(extracted)
    with tarfile.open(source) as archive:
        source_names = archive.getnames()
        assert not any(
            ".sqlite3" in name or "/.venv/" in name or "/.lsr/" in name for name in source_names
        )
    manifest = json.loads(
        (root / "benchmarks/baselines/v1-manifest.json").read_text(encoding="utf-8")
    )
    with zipfile.ZipFile(root / "benchmarks/baselines/lsr-v1-0.1.2.zip") as archive:
        for name, expected in manifest["files"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == expected
    report = {
        "wheel": str(wheel),
        "sdist": str(source),
        "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "sdist_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "required_members": members,
        "required_members_present": True,
        "wheel_files": len(names),
        "sdist_files": len(source_names),
        "temporary_databases_excluded": True,
        "baseline_hashes_verified": len(manifest["files"]),
        "extracted_to": str(extracted),
    }
    output = root / "reports/v2-packaging.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
