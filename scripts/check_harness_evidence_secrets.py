"""Check retained evidence for the exact staged provider key without printing it."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--secret-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    key = args.secret_file.read_bytes().strip()
    if len(key) < 16:
        raise SystemExit("Unexpected key format; no credential value printed")
    matches, scanned = [], 0
    for path in args.root.rglob("*"):
        if not path.is_file() or any(
            p in {"suite_snapshot", "__pycache__", ".matplotlib"}
            for p in path.relative_to(args.root).parts
        ):
            continue
        scanned += 1
        if key in path.read_bytes():
            matches.append(str(path.relative_to(args.root)))
    result = {
        "passed": not matches,
        "scanned_files": scanned,
        "plaintext_secret_occurrences": len(matches),
        "matched_paths_only": matches,
        "credential_value_printed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    raise SystemExit(1 if matches else 0)


if __name__ == "__main__":
    main()
