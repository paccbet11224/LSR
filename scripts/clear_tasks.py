"""Run only after exiting LSR. API configuration and workspace files are preserved."""

import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from lsr.maintenance import clear_tasks  # noqa: E402

if __name__ == "__main__":
    for database in [PROJECT / ".lsr/state.sqlite3", PROJECT / ".lsr/real/state.sqlite3"]:
        print(json.dumps(clear_tasks(database), ensure_ascii=False))
