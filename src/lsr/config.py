"""Validated TOML configuration. Secrets remain in the provider, never in records."""

import os
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from .models import DEFAULT_PERMISSIONS, Budget, Record
from .profiles import Profile, features


class AgentConfig(Record):
    name: str = "LSR"
    instructions: str = "Help the user. Delegate only when useful. Verify meaningful results."
    default_tool_permissions: set[str] = Field(default_factory=lambda: set(DEFAULT_PERMISSIONS))
    default_skills: list[str] = Field(default_factory=list)
    memory_namespace: str = "default"
    policy: dict = Field(default_factory=dict)


class LLMConfig(Record):
    provider: Literal["mock", "openai"] = "mock"
    model: str = "mock-model"
    base_url: str = "https://api.openai.com/v1"
    timeout: float = Field(default=60, gt=0)
    max_retries: int = Field(default=2, ge=0, le=10)
    temperature: float | None = None
    api_key_env: str = "LSR_API_KEY"
    output_token_parameter: Literal["max_completion_tokens", "max_tokens"] = "max_completion_tokens"
    response_format: Literal["json_object"] | None = None
    requests_per_minute: int | None = Field(default=None, gt=0)
    tokens_per_minute: int | None = Field(default=None, gt=0)
    rate_window_seconds: float = Field(default=60, gt=0)


class RuntimeConfig(Record):
    final_output_format: Literal["text", "json_object"] = "text"
    max_concurrent_runs: int = Field(default=3, gt=0)
    max_concurrent_llm_calls: int = Field(default=3, gt=0)
    max_concurrent_tool_calls: int = Field(default=8, gt=0)
    max_concurrent_control_calls: int = Field(default=1, gt=0)
    max_active_sessions: int = Field(default=100, gt=0)
    max_queued_runs: int = Field(default=100, gt=0)
    max_child_sessions_per_session: int = Field(default=8, ge=0)
    max_session_depth: int = Field(default=4, ge=0)
    context_tokens: int = Field(default=32000, gt=0)
    output_tokens: int = Field(default=1024, gt=0)
    recent_messages: int = Field(default=50, gt=0)
    max_file_bytes: int = Field(default=1048576, gt=0)
    max_artifact_bytes: int = Field(default=2097152, gt=0)


class StorageConfig(Record):
    database_path: Path = Path(".lsr/state.sqlite3")
    artifact_path: Path = Path(".lsr/artifacts")
    workspace_path: Path = Path(".lsr/workspaces")


class SkillsConfig(Record):
    directory: Path | None = None


class LoggingConfig(Record):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "WARNING"


class Settings(Record):
    profile: Profile = "lsr_v2"
    feature_flags: dict[str, bool] = Field(default_factory=dict)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
    budget: Budget = Field(default_factory=Budget)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    skills: SkillsConfig = Field(default_factory=SkillsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    def resolved_features(self):
        return features(self.profile, self.feature_flags)

    @model_validator(mode="after")
    def validate_features(self):
        self.resolved_features()
        return self

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Settings":
        data = tomllib.loads(Path(path).read_text(encoding="utf-8")) if path else {}
        config = cls.model_validate(data)
        for variable, field in [("LSR_MODEL", "model"), ("LSR_BASE_URL", "base_url")]:
            if os.environ.get(variable):
                setattr(config.llm, field, os.environ[variable])
        return config
