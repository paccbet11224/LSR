"""Audit recorded timeout boundaries without model text, new calls or changed records."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for path in args.root.glob("trials/*/*/*/record.json"):
        row = json.loads(path.read_text())
        if row.get("phase") != "formal" or row["terminal_status"] != "timeout":
            continue
        trace = next(path.parent.glob("official/tasks/*/provider-trace/transactions.jsonl"))
        transaction = json.loads(trace.read_text().splitlines()[-1])
        response = transaction.get("response", {})
        body = response.get("body", {}).get("value", {})
        body = body if isinstance(body, dict) else {}
        choices = body.get("choices") or [{}]
        error = str(transaction.get("error") or "")
        start, end = transaction.get("started_epoch"), transaction.get("finished_epoch")
        rows.append(
            {
                "task_id": row["task_id"],
                "profile": row["profile"],
                "native_seconds": row["end_to_end_latency"],
                "last_http_seconds": end - start if start is not None and end is not None else None,
                "http_status": response.get("status"),
                "outcome": transaction.get("outcome"),
                "complete": transaction.get("complete"),
                "error_class_only": error.split(":")[0],
                "finish_reason": choices[0].get("finish_reason"),
                "completion_tokens": (body.get("usage") or {}).get("completion_tokens"),
            }
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
