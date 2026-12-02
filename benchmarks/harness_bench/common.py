"""Evidence identities and atomic, append-only trial storage."""

import hashlib
import json
import os
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    os.replace(temp, path)


def source_identity(root):
    root = Path(root)
    paths = sorted(
        [
            *(root / "src/lsr").rglob("*.py"),
            *(root / "src/lsr").rglob("*.sql"),
            *(root / "src/lsr").rglob("SKILL.md"),
            *(root / "benchmarks/harness_bench").rglob("*.py"),
            root / "benchmarks/harness_bench/docker/Dockerfile",
            root / "benchmarks/harness_bench/docker/entrypoint.sh",
            root / "benchmarks/harness_bench/docker/requirements.lock",
            root / "pyproject.toml",
        ]
    )
    return digest({p.relative_to(root).as_posix(): file_hash(p) for p in paths})


def snapshot_source(root, output):
    """Preserve the exact runtime/adapter source used by a trial protocol."""
    import zipfile

    root, output = Path(root), Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        return
    paths = []
    for base in [root / "src/lsr", root / "benchmarks/harness_bench"]:
        paths.extend(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths += [root / "pyproject.toml", root / "benchmarks/__init__.py"]
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(paths):
            archive.write(path, path.relative_to(root).as_posix())
