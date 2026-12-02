CREATE TABLE IF NOT EXISTS run_dependencies (
 run_id TEXT NOT NULL REFERENCES runs(id),
 dependency_id TEXT NOT NULL REFERENCES runs(id),
 PRIMARY KEY(run_id, dependency_id)
);
CREATE INDEX IF NOT EXISTS dependency_wakeup ON run_dependencies(dependency_id);
CREATE TABLE IF NOT EXISTS provider_requests (
 id TEXT PRIMARY KEY, provider TEXT NOT NULL, run_id TEXT NOT NULL REFERENCES runs(id),
 admitted_at REAL NOT NULL, estimated_tokens INTEGER NOT NULL,
 reserved_tokens INTEGER NOT NULL, actual_tokens INTEGER,
 cached_tokens INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS provider_window ON provider_requests(provider, admitted_at);
