"""Validated RPC result contracts; JSON Schema exports come from these same types."""

from typing import Any

from pydantic import create_model

from lsr.models import Budget, Record, Run, Session


class SessionDescriptor(Record):
    session_id: str
    title: str
    objective: str
    summary: str
    kind: str
    status: str
    active_run_status: str | None
    last_active_at: float
    latest_artifact_refs: list[str]


class SessionListResult(Record):
    sessions: list[SessionDescriptor]
    next_cursor: str | None


class SpawnResult(Record):
    session_id: str
    run_id: str | None
    status: str
    parent_session_id: str
    effective_budget: Budget
    effective_permissions: list[str]


class SendResult(Record):
    message_id: str
    run_id: str
    status: str


class BatchItem(SpawnResult):
    client_ref: str


class BatchResult(Record):
    batch_id: str
    items: list[BatchItem]


class InspectResult(Record):
    session: Session
    active_run: Run | None
    recent_runs: list[Run]
    budget_usage: dict[str, Any]
    artifacts: list[dict[str, Any]]
    recent_messages: list[dict[str, Any]]


class RunResult(Record):
    run_id: str
    session_id: str
    status: str
    result_summary: str
    artifact_refs: list[str]
    error: dict[str, Any] | None


class WaitResult(Record):
    completed_runs: list[RunResult]
    pending_runs: list[RunResult]
    failed_runs: list[RunResult]
    cancelled_runs: list[RunResult]
    timed_out: bool


class DelegateItem(Record):
    client_ref: str
    session_id: str
    run_id: str


class DelegateResult(Record):
    batch_id: str
    items: list[DelegateItem]
    results: WaitResult | None


class RunState(Record):
    run_id: str
    status: str


class SuspendResult(RunState):
    suspend_requested: bool


class SessionState(Record):
    session_id: str
    status: str


class ArtifactMetadata(Record):
    artifact_id: str
    agent_id: str
    producer_session_id: str
    producer_run_id: str
    name: str
    media_type: str
    version: int
    content_hash: str
    storage_ref: str
    metadata: dict[str, Any]
    created_at: float
    size: int
    supersedes_id: str | None


class ArtifactReadResult(ArtifactMetadata):
    content: str
    offset: int
    total_characters: int
    truncated: bool


class MemoryRecord(Record):
    memory_id: str
    agent_id: str
    namespace: str
    scope: str
    key: str
    content: str
    tags: list[str]
    source_session_id: str
    source_artifact_id: str | None
    created_at: float
    updated_at: float
    version: int


class SkillMetadata(Record):
    name: str
    description: str
    version: str | None = None
    content_hash: str
    resources: list[str] = []


class LoadedSkill(SkillMetadata):
    instructions: str


def result(name: str, **fields):
    return create_model(
        name, __base__=Record, **{key: (value, ...) for key, value in fields.items()}
    )


RESULT_MODELS = {
    "session.list": SessionListResult,
    "session.spawn": SpawnResult,
    "session.spawn_batch": BatchResult,
    "session.delegate": DelegateResult,
    "session.send": SendResult,
    "session.inspect": InspectResult,
    "session.wait": WaitResult,
    "session.cancel": result("CancelResult", runs=list[RunState]),
    "session.resume": RunState,
    "session.suspend": SuspendResult,
    "session.archive": SessionState,
    "artifact.write": ArtifactMetadata,
    "artifact.read": ArtifactReadResult,
    "artifact.list": result("ArtifactListResult", artifacts=list[ArtifactMetadata]),
    "memory.search": result("MemorySearchResult", memories=list[MemoryRecord]),
    "memory.read": MemoryRecord,
    "memory.write": MemoryRecord,
    "memory.update": MemoryRecord,
    "memory.delete": result("MemoryDeleteResult", memory_id=str, deleted=bool),
    "skills.list": result("SkillsResult", skills=list[SkillMetadata]),
    "skills.load": LoadedSkill,
    "context.compact": result("CompactResult", context_revision=int, summary_position=int),
    "file.list": result("FileListResult", entries=list[dict[str, Any]]),
    "file.read": result("FileReadResult", path=str, content=str),
    "file.write": result("FileWriteResult", path=str, size=int),
    "file.mkdir": result("FileMkdirResult", path=str, exists=bool),
    "file.exists": result("FileExistsResult", path=str, exists=bool),
}
