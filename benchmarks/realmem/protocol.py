"""Allowlisted, chronological views of RealMem; annotations never enter model inputs."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Event:
    ordinal: int
    kind: str
    session_index: int
    query_id: str | None
    payload_json: str

    @property
    def payload(self):
        return json.loads(self.payload_json)


@dataclass
class Episode:
    digest: str
    events: list[Event]
    # Host-only source mapping for exports. Never passed to the runtime's model.
    source_sessions: dict[str, str]

    @classmethod
    def load(cls, path: Path):
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8-sig")))

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("dialogues"), list):
            raise ValueError("Expected RealMem object with a dialogues list")
        events, source_sessions, query_ids = [], {}, set()
        for index, session in enumerate(data["dialogues"], 1):
            turns = session.get("dialogue_turns")
            if not isinstance(turns, list) or not turns:
                raise ValueError("Each dialogue must contain nonempty dialogue_turns")
            visible = []
            for position, turn in enumerate(turns, 1):
                if turn.get("speaker") not in {"User", "Assistant"}:
                    raise ValueError("Unsupported speaker")
                content = turn.get("content")
                # The pinned release contains an empty Assistant response. Keep
                # its position rather than changing provenance IDs or rejecting it.
                if not isinstance(content, str):
                    raise ValueError("Dialogue content must be text")
                source_ref = f"s{index:04d}:t{position:04d}"
                visible.append(
                    dict(source_ref=source_ref, speaker=turn["speaker"], content=content)
                )
                source_sessions[source_ref] = str(
                    session.get("session_identifier", f"session_{index}")
                )
                is_query = turn.get("is_query", False)
                if not isinstance(is_query, bool):
                    raise ValueError("is_query must be a boolean")
                if is_query:
                    if not content.strip():
                        raise ValueError("Empty query cannot be evaluated")
                    if turn["speaker"] != "User":
                        raise ValueError("Only User turns may be queries")
                    qid = turn.get("query_id") or f"query-{index}-{position}"
                    if not isinstance(qid, str) or qid in query_ids:
                        raise ValueError("Query IDs must be unique strings")
                    query_ids.add(qid)
                    # Deliberately exclude the current session's other turns, time,
                    # topic, project ID, reference answer, and annotated memories.
                    events.append(
                        Event(
                            len(events),
                            "query",
                            index,
                            qid,
                            canonical({"question": content.strip()}),
                        )
                    )
            # All queries precede this commit, matching upstream eval_mem0.py.
            events.append(Event(len(events), "observe", index, None, canonical({"turns": visible})))
        if not events:
            raise ValueError("Episode must not be empty")
        return cls(fingerprint(data), events, source_sessions)
