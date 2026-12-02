"""Strict RPC argument schemas. Caller identity is never accepted from model arguments."""

from typing import Any, Literal

from pydantic import Field

from lsr.models import Budget, Record


class Empty(Record):
    pass


class SessionList(Record):
    query: str = ""
    kinds: list[Literal["main", "root", "child", "control"]] | None = None
    statuses: list[Literal["ACTIVE", "SUSPENDED", "ARCHIVED"]] | None = None
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = None


class Spawn(Record):
    title: str = Field(default="", max_length=300)
    objective: str = Field(
        min_length=1,
        max_length=20000,
        description="The initial task input: automatically executed by the first Run when start=true (default).",
    )
    instructions: str = ""
    kind: Literal["root", "child"] = "child"
    context: dict[str, Any] = Field(default_factory=dict)
    artifact_refs: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    requested_tools: list[str] | None = Field(
        default=None,
        description="Omit to inherit authorized capabilities. If specified, use permission capabilities such as session:spawn or artifact:read, NOT provider function names.",
    )
    model: str | None = None
    budget: Budget | None = None
    start: bool = Field(
        default=True,
        description="Immediately schedule the first Run with objective as input. Do NOT send another message to start it. False creates an idle session only.",
    )
    idempotency_key: str | None = None
    client_ref: str | None = Field(
        default=None,
        min_length=1,
        description="Optional item label. Use unique explicit labels for dependencies within a batch. Omitted labels are generated and returned; use returned run_ids for later waits.",
    )
    constraints: list[str] = Field(default_factory=list)
    global_objective: str = ""
    expected_output: str = ""
    acceptance_criteria: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    accept_dependency_failures: bool = False
    priority_hint: Literal["interactive", "normal", "background"] = "normal"


class SpawnBatch(Record):
    items: list[Spawn] = Field(min_length=1, max_length=100)
    idempotency_key: str | None = None


class DelegatedTask(Record):
    objective: str = Field(
        min_length=1,
        max_length=20000,
        description="Prefer a short task (about 512 characters or less) with shared input names. Do not transcribe records; pass large inputs by readable artifact_refs or shared tools. Longer valid objectives remain accepted.",
    )
    context: dict[str, Any] = Field(default_factory=dict)
    artifact_refs: list[str] = Field(default_factory=list)
    expected_output: str = ""
    constraints: list[str] = Field(default_factory=list)
    client_ref: str | None = Field(default=None, min_length=1)
    depends_on: list[str] = Field(default_factory=list)


class Delegate(Record):
    items: list[DelegatedTask] = Field(min_length=1, max_length=100)
    wait: bool = Field(
        default=True,
        description="Return completed results in this call. False starts work and returns IDs so you can do local work before session_wait.",
    )
    timeout_seconds: float | None = Field(default=None, ge=0)


class Send(Record):
    session_id: str
    message: str = Field(
        min_length=1,
        max_length=100000,
        description="Input for a NEW sequential Run. This does not update the currently running Run. Spawned work is already started by default; wait for its returned run_id instead of sending the same task again.",
    )
    artifact_refs: list[str] = Field(default_factory=list)
    idempotency_key: str | None = None


class Inspect(Record):
    session_id: str
    include_recent_messages: bool = False
    include_runs: bool = False
    include_artifacts: bool = True
    message_limit: int = Field(default=10, ge=1, le=100)


class Wait(Record):
    run_ids: list[str] = Field(min_length=1, max_length=100)
    mode: Literal["all", "any"] = "all"
    timeout_seconds: float | None = Field(default=None, ge=0)


class Cancel(Record):
    session_id: str | None = None
    run_id: str | None = None
    cascade: bool = False
    reason: str = ""


class RunID(Record):
    run_id: str


class SessionID(Record):
    session_id: str


class ArtifactWrite(Record):
    name: str = Field(min_length=1, max_length=300)
    media_type: str = "text/plain"
    content: Any = None
    file_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    supersedes_id: str | None = None


class ArtifactRead(Record):
    artifact_id: str
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=16000, ge=1, le=100000)


class ArtifactList(Record):
    session_id: str | None = None
    run_id: str | None = None
    media_type: str | None = None
    name: str | None = None
    created_after: float | None = None
    limit: int = Field(default=30, ge=1, le=100)


class MemorySearch(Record):
    query: str = ""
    namespace: str | None = None
    scope: str | None = None
    limit: int = Field(default=10, ge=1, le=100)


class MemoryID(Record):
    memory_id: str


class MemoryWrite(Record):
    key: str = Field(min_length=1, max_length=300)
    content: str = Field(max_length=100000)
    namespace: str | None = None
    scope: str = "agent"
    tags: list[str] = Field(default_factory=list)
    source_artifact_id: str | None = None


class MemoryUpdate(Record):
    memory_id: str
    content: str = Field(max_length=100000)
    expected_version: int = Field(ge=1)


class SkillName(Record):
    name: str


class FilePath(Record):
    path: str = "."
    workspace_id: str | None = None


class FileWrite(Record):
    path: str
    content: str
    workspace_id: str | None = None


class Compact(Record):
    summary: str = Field(min_length=1, max_length=20000)
