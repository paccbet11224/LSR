from pathlib import Path

import pytest

from lsr import Settings
from lsr.config import StorageConfig


@pytest.fixture
def settings(tmp_path: Path):
    result = Settings()
    result.storage = StorageConfig(
        database_path=tmp_path / "state.sqlite3",
        artifact_path=tmp_path / "artifacts",
        workspace_path=tmp_path / "workspaces",
    )
    result.budget.max_steps = 100
    result.budget.max_llm_calls = 100
    result.budget.timeout_seconds = 10
    return result
