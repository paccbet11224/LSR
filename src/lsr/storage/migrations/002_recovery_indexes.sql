CREATE INDEX IF NOT EXISTS tools_run_status ON tool_calls(run_id, status);
CREATE INDEX IF NOT EXISTS wait_events_type ON events(type, sequence);
CREATE INDEX IF NOT EXISTS reservation_parent ON budget_reservations(parent_run_id, settled);
CREATE INDEX IF NOT EXISTS inputs_run ON pending_inputs(run_id);
CREATE INDEX IF NOT EXISTS artifacts_agent ON artifacts(agent_id, session_id, run_id);
CREATE INDEX IF NOT EXISTS memories_scope ON memories(agent_id, namespace, scope);
CREATE INDEX IF NOT EXISTS outputs_delivery ON channel_outputs(delivered_at, run_id);
