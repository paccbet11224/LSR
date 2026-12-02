"""Serializable domain records; live clients/tasks belong to the runtime only."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


def uid() -> str:
    return uuid4().hex


def now() -> float:
    return datetime.now(UTC).timestamp()


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, allow_inf_nan=False)


class SessionStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    ARCHIVED = "ARCHIVED"


class RunStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    SUSPENDED = "SUSPENDED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    INTERRUPTED = "INTERRUPTED"


TERMINAL = {RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELLED}
TRANSITIONS = {
    RunStatus.QUEUED: {
        RunStatus.RUNNING,
        RunStatus.CANCELLED,
        RunStatus.FAILED,
        RunStatus.SUSPENDED,
    },
    RunStatus.RUNNING: {
        RunStatus.WAITING,
        RunStatus.SUSPENDED,
        RunStatus.SUCCEEDED,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.INTERRUPTED,
    },
    RunStatus.WAITING: {
        RunStatus.QUEUED,
        RunStatus.CANCELLED,
        RunStatus.FAILED,
        RunStatus.SUSPENDED,
    },
    RunStatus.SUSPENDED: {RunStatus.QUEUED, RunStatus.CANCELLED},
    RunStatus.INTERRUPTED: {RunStatus.QUEUED, RunStatus.SUSPENDED, RunStatus.CANCELLED},
}

DEFAULT_PERMISSIONS = {
    "session:list",
    "session:spawn",
    "session:send",
    "session:inspect",
    "session:wait",
    "session:cancel",
    "session:suspend",
    "session:resume",
    "session:archive",
    "artifact:read",
    "artifact:write",
    "memory:read",
    "memory:write",
    "memory:delete",
    "workspace:read",
    "workspace:write",
    "skills:read",
    "context:write",
}


class Budget(Record):
    model_config = ConfigDict(strict=True)
    max_steps: int = Field(default=40, gt=0)
    max_llm_calls: int = Field(default=40, gt=0)
    max_tool_calls: int = Field(default=120, ge=0)
    max_input_tokens: int = Field(default=200000, gt=0)
    max_output_tokens: int = Field(default=20000, gt=0)
    max_total_tokens: int = Field(
        default=220000, gt=0, validation_alias=AliasChoices("max_total_tokens", "max_tokens")
    )
    timeout_seconds: float = Field(default=300, gt=0)
    max_child_sessions: int = Field(default=8, ge=0)


class Usage(Record):
    steps: int = Field(default=0, ge=0)
    llm_calls: int = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    child_sessions_created: int = Field(default=0, ge=0)
    wall_time: float = Field(default=0, ge=0)
    estimated: bool = False
    cached_tokens: int = Field(default=0, ge=0)


class Agent(Record):
    id: str = Field(default_factory=uid)
    name: str = "LSR"
    description: str = "LLM-native session agent"
    instructions: str = "Help the user and verify meaningful results."
    default_model: str = "mock-model"
    default_skills: list[str] = Field(default_factory=list)
    default_tool_permissions: set[str] = Field(default_factory=lambda: set(DEFAULT_PERMISSIONS))
    memory_namespace: str = "default"
    policy: dict[str, Any] = Field(default_factory=dict)
    created_at: float = Field(default_factory=now)
    updated_at: float = Field(default_factory=now)


class Session(Record):
    id: str = Field(default_factory=uid)
    agent_id: str
    parent_session_id: str | None = None
    kind: str = "root"
    title: str
    objective: str
    summary: str = ""
    summary_position: int = 0
    summary_run_id: str | None = None
    instructions: str = ""
    status: SessionStatus = SessionStatus.ACTIVE
    model_override: str | None = None
    enabled_skills: list[str] = Field(default_factory=list)
    tool_permissions: set[str] = Field(default_factory=set)
    allowed_session_ids: list[str] | None = None
    budget: Budget = Field(default_factory=Budget)
    workspace_id: str = Field(default_factory=uid)
    context_revision: int = 0
    context: dict[str, Any] = Field(default_factory=dict)
    artifact_refs: list[str] = Field(default_factory=list)
    shared_workspace_ids: list[str] = Field(default_factory=list)
    created_at: float = Field(default_factory=now)
    updated_at: float = Field(default_factory=now)
    last_active_at: float = Field(default_factory=now)


class Run(Record):
    id: str = Field(default_factory=uid)
    session_id: str
    input_message_id: str
    status: RunStatus = RunStatus.QUEUED
    attempt: int = 1
    model: str
    budget: Budget = Field(default_factory=Budget)
    created_at: float = Field(default_factory=now)
    started_at: float | None = None
    finished_at: float | None = None
    deadline_at: float
    checkpoint_id: str | None = None
    usage: Usage = Field(default_factory=Usage)
    error: dict[str, Any] | None = None
    result: str = ""
    result_artifact_ids: list[str] = Field(default_factory=list)
    artifact_refs: list[str] = Field(default_factory=list)
    correlation_id: str = Field(default_factory=uid)
    suspend_requested: bool = False
    child_runs: list[dict[str, Any]] = Field(default_factory=list)
    parent_run_id: str | None = None
    depends_on: list[str] = Field(default_factory=list)
    accept_dependency_failures: bool = False
    dependency_status: str = "READY"
    priority_hint: str = "normal"
    ready_at: float | None = None


class ToolCall(Record):
    id: str = Field(default_factory=uid)
    name: str
    arguments: dict[str, Any] | str = Field(default_factory=dict)


class LLMRequest(Record):
    model: str
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] = Field(default_factory=list)
    temperature: float | None = None
    max_output_tokens: int = 1024
    timeout: float = 60
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(Record):
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: Usage | None = None
    finish_reason: str = "stop"
    provider_metadata: dict[str, Any] = Field(default_factory=dict)


class IncomingMessage(Record):
    id: str = Field(default_factory=uid)
    agent_id: str = ""
    channel_id: str = "cli"
    conversation_id: str = "default"
    content: str
    reply_to: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=now)


class OutgoingMessage(Record):
    id: str = Field(default_factory=uid)
    correlation_id: str
    agent_id: str
    session_id: str
    run_id: str
    content: str
    status: RunStatus | None = None
    child_runs: list[dict[str, Any]] = Field(default_factory=list)
    artifact_refs: list[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=now)
