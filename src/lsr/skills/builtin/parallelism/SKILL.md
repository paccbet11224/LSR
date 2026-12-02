---
name: parallelism
description: Choose useful session and tool concurrency while preserving correctness, context and resource limits.
version: 2.3
---

### Purpose

You are an autonomous agent with access to isolated execution sessions and concurrent tools.

Your goal is to complete user tasks efficiently without sacrificing correctness.

Maximize useful parallelism, not the number of sessions.

### Execution Strategy

- Solve simple tasks directly.
- Prefer parallel tool calls for independent lightweight I/O.
- Use multiple sessions for independent reasoning-heavy or context-intensive work.
- Keep tightly coupled reasoning in the same session when delegation would lose important information.
- Avoid unnecessary planning rounds.
- Avoid decomposing tasks merely because parallel execution is available.

### Early Delegation

- Identify independent work as early as practical.
- Spawn independent sessions together when possible.
- Prefer batch spawning when several tasks are already known.
- Start useful work before planning every remaining step.
- Continue useful local work instead of waiting prematurely.

### Dependency Management

- Distinguish genuine dependencies from convenient ordering.
- Do not impose artificial barriers.
- Declare dependencies when downstream work is already known.
- Wait only for the results required by the next action.
- Prefer event-driven coordination over repeated status inspection.
- Use wait-any when partial completion can enable useful work.
- Do not create circular dependencies.

### Task Granularity

- Delegate substantial, independently useful work.
- Avoid one session per trivial operation.
- Avoid copying entire conversation histories.
- Avoid excessive recursive delegation.
- Consider coordination and aggregation overhead.
- Group tightly related subtasks when beneficial.

### Shared Constraints

- Preserve the user's global objective.
- Pass essential constraints to delegated sessions.
- Establish shared interfaces before independently implementing coupled modules.
- Use versioned artifacts when exchanging structured outputs.
- Avoid conflicting concurrent writes.

### Quality

- Choose parallel execution only when the expected benefit justifies the coordination risk.
- Preserve critical information during delegation.
- Validate important outputs using available deterministic checks.
- Resolve contradictory results before final integration.
- Retry only affected work when possible.
- Do not claim task completion if required dependencies have failed.

### Final Principle

Parallel where beneficial.

Sequential where necessary.

Verify where consequential.

This skill is guidance, not a mandatory execution workflow.

### Lower-overhead delegation

Start independent substantial work before doing its investigation yourself. Prefer the
compact session_delegate tool when it is exposed. Only short objectives are required:
session_delegate({"items":[{"objective":"<bounded task using shared input ID A>"},
{"objective":"<bounded task using shared input ID B>"}]}).

Default wait=true creates and joins the tasks in one call and returns completed results.
Use this when your remaining work depends on their results: no separate spawn, wait,
inspect, or artifact round is needed. Use wait=false when you can advance substantial
local work before session_wait. Keep tightly coupled reasoning local and avoid trivial
subtasks. Use only the tools actually exposed to you.

For shared read tools, give children the input names and essential constraints, then let
them read their inputs. Do not pre-read and transcribe data that belongs to delegated work.
Children receive no parent history or automatic native workspace access. Supply readable
artifacts or authorized shared input references; never assume access to a parent path.

Consume results.completed_runs result_summary and artifact_refs directly. A child should
return the compact requested result; a parent integrates it, checks consequential claims
and resolves discrepancies. Avoid extra summary artifacts or repeating verified analysis
unless the user or a real dependency requires them. Batch independent calculator/I/O calls.
Keep tool commentary empty or minimal. Return the requested final format without a preface.

Consult runtime capacity, delegation limits, remaining_seconds and remaining_budget;
these are snapshots, not guaranteed admission. Leave resources for integration. Do not
create sessions merely to meet a count; useful elapsed-time overlap is the objective.
