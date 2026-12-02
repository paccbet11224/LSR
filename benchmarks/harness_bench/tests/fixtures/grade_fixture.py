"""Independent small grader over durable artifacts, not a fixed returned score."""

import json
import sys
from pathlib import Path


def evaluate(workspace):
    root = Path(workspace)
    amounts = json.loads((root / "input.json").read_text())["amounts"]
    try:
        output = json.loads((root / "result.json").read_text())
    except (FileNotFoundError, ValueError):
        output = {}
    return {
        "sum": {"pass": output.get("sum") == sum(amounts)},
        "count": {"pass": output.get("count") == len(amounts)},
        "receipt": {"pass": output.get("verified") is True},
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(sys.argv[1])))
