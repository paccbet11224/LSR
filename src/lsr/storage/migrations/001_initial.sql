PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO schema_version VALUES (1);
CREATE TABLE IF NOT EXISTS agents (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
 parent_id TEXT REFERENCES sessions(id), status TEXT NOT NULL, data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_agent ON sessions(agent_id, status);
CREATE TABLE IF NOT EXISTS messages (
 position INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
 session_id TEXT NOT NULL REFERENCES sessions(id),
 run_id TEXT REFERENCES runs(id) DEFERRABLE INITIALLY DEFERRED,
 role TEXT NOT NULL, data TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_session ON messages(session_id, position);
CREATE TABLE IF NOT EXISTS runs (
 id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id),
 status TEXT NOT NULL, input_message_id TEXT NOT NULL REFERENCES messages(id), data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_status ON runs(status);
CREATE INDEX IF NOT EXISTS runs_session ON runs(session_id);
CREATE TABLE IF NOT EXISTS tool_calls (
 id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id), call_id TEXT NOT NULL,
 name TEXT NOT NULL, arguments TEXT NOT NULL, status TEXT NOT NULL,
 result TEXT, side_effect TEXT, started_at REAL, finished_at REAL,
 UNIQUE(run_id, call_id)
);
CREATE TABLE IF NOT EXISTS artifacts (
 id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
 session_id TEXT NOT NULL REFERENCES sessions(id), run_id TEXT REFERENCES runs(id),
 name TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL,
 UNIQUE(session_id, name, version)
);
CREATE TABLE IF NOT EXISTS memories (
 id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
 namespace TEXT NOT NULL, scope TEXT NOT NULL, key TEXT NOT NULL, data TEXT NOT NULL,
 UNIQUE(agent_id, namespace, scope, key)
);
CREATE TABLE IF NOT EXISTS events (
 sequence INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, type TEXT NOT NULL,
 agent_id TEXT NOT NULL REFERENCES agents(id), session_id TEXT REFERENCES sessions(id),
 run_id TEXT REFERENCES runs(id), correlation_id TEXT, timestamp REAL NOT NULL, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_run ON events(run_id, sequence);
CREATE TABLE IF NOT EXISTS checkpoints (
 id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),
 session_id TEXT NOT NULL REFERENCES sessions(id), data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wait_conditions (
 run_id TEXT PRIMARY KEY REFERENCES runs(id), data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pending_inputs (
 id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
 session_id TEXT REFERENCES sessions(id), run_id TEXT REFERENCES runs(id), data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS budget_reservations (
 child_run_id TEXT PRIMARY KEY REFERENCES runs(id),
 parent_run_id TEXT NOT NULL REFERENCES runs(id), data TEXT NOT NULL, settled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS idempotency (
 scope TEXT NOT NULL, key TEXT NOT NULL, result TEXT NOT NULL, PRIMARY KEY(scope, key)
);
CREATE TABLE IF NOT EXISTS llm_reservations (
 run_id TEXT PRIMARY KEY REFERENCES runs(id), input_tokens INTEGER NOT NULL,
 output_tokens INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS channel_outputs (
 run_id TEXT PRIMARY KEY REFERENCES runs(id), data TEXT NOT NULL, delivered_at REAL
);

