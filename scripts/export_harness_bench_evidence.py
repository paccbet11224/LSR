"""Copy retained evaluation evidence to D: without redundant upstream suite copies."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    source = args.source.resolve()
    destination = args.destination.resolve()
    if destination == source or source in destination.parents:
        raise SystemExit("Destination must be outside source")
    inventory = []
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if not path.is_file() or any(
            p in {"suite_snapshot", "__pycache__", ".matplotlib"} for p in relative.parts
        ):
            continue
        if path.is_symlink():
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        inventory.append(
            {
                "path": relative.as_posix(),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    manifest = {
        "source_root": str(source),
        "destination_root": str(destination),
        "excluded": [
            "suite_snapshot (redundant upstream task packages, pinned separately)",
            "__pycache__",
            ".matplotlib",
        ],
        "records_preserved_without_rewriting": True,
        "path_mapping": "Replace source_root with destination_root for retained evidence paths",
        "files": inventory,
    }
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "export_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "exported_files": len(inventory),
                "bytes": sum(i["bytes"] for i in inventory),
                "destination": str(destination),
            }
        )
    )


if __name__ == "__main__":
    main()
