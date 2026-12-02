"""Use this checkout's launcher even if an older wheel is installed in .venv."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lsr.launcher import main  # noqa: E402

if __name__ == "__main__":
    main()
