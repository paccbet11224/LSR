"""Audit development-only tool failures without consulting official grading checks."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    report = []
    for record_path in args.root.glob("trials/*/*/*/record.json"):
        record = json.loads(record_path.read_text())
        if record.get("phase") != "development_smoke":
            continue
        seen, failures, kinds = set(), [], Counter()
        for path in record_path.parent.glob("official/tasks/*/provider-trace/transactions.jsonl"):
            for line in path.read_text().splitlines():
                transaction = json.loads(line)
                request = transaction.get("request", {}).get("body", {}).get("value", {})
                if not isinstance(request, dict):
                    continue
                for message in request.get("messages", []):
                    key = message.get("tool_call_id")
                    if message.get("role") != "tool" or key in seen:
                        continue
                    seen.add(key)
                    try:
                        result = json.loads(message["content"])
                    except (ValueError, TypeError):
                        continue
                    if not result.get("ok"):
                        failures.append({"kind": "runtime_tool_error", "error": result.get("error")})
                    data = result.get("data", {})
                    if isinstance(data, dict) and data.get("returncode", 0) != 0:
                        text = data.get("stderr", "")
                        matches = re.findall(r"(?:PermissionError|ModuleNotFoundError|FileNotFoundError|SyntaxError|OSError|ImportError)[^\n]*", text)
                        kinds.update([m.split(":", 1)[0] for m in matches] or ["task_command_nonzero"])
                        failures.append({"kind": "task_command_nonzero", "infrastructure_error_excerpts": matches[:3]})
        report.append({"task_id": record["task_id"], "unique_tool_results": len(seen), "command_error_types": dict(kinds), "failures": failures})
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
