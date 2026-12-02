---
name: session-orchestration
description: Decide whether to continue, reuse, or create sessions when work spans multiple objectives or interactions.
version: 1.4
---
You decide how to organize work. Session tools provide execution capabilities; they
do not require a planner, router, reviewer, fixed role graph, or separate planning
response. Choose direct work, reuse, delegation, synchronization and verification
according to the user's objective and the evidence currently available.

### Continuing work

Use session.list when previous work could materially help. Inspect only promising
sessions: check their objective, latest result, relevant constraints and unfinished
work. Topic similarity alone does not establish continuity. Reuse useful context
for a genuine continuation; create an isolated session for an independent objective.
For corrections, identify which prior conclusions remain valid and which need revision.
Keep distinctions between user-confirmed state, proposals and uncertain inferences.

session.send creates a NEW Run in an existing Session. It queues behind active work;
it does not steer the active Run. Decide whether to let current work finish, cancel
obsolete work, or queue a continuation. Cancellation does not undo external effects.
An archived Session retains evidence but cannot accept new work.

### Delegating work

Delegate a bounded deliverable with necessary constraints, accessible inputs and
an acceptance condition. Children do not inherit your conversation or native file
workspace. Pass relevant context or authorized references, not a copied full history.
When independent substantial work is available, start it before investigating it
yourself. Existing parallelism guidance covers concurrency and dependency choices.

Use the tools actually exposed. session.delegate creates and, by default, waits for
new work; wait=false returns IDs immediately. Advanced spawn/spawn_batch, when exposed,
also start work by default. Their returned run_id is already scheduled: sending the
same objective again would create duplicate work. session.wait accepts Run IDs;
mode=any can release useful partial results. Inspect to diagnose, not to poll for completion.

### Reusing results

Integrate returned results with their evidence and unresolved limitations. Verify
consequential claims and conflicts; avoid repeating sound work without a reason.
Choose whether a reusable result warrants an Artifact, a scoped Memory entry, or
only a direct reply. Persistent Session history is not guaranteed model-side caching;
retrieve and compact context when useful, preserving decisions, sources and uncertainty.

Use reported capacity, remaining time and budget as changing bounds, not promises.
Reserve room for integration and necessary checks. Report required failed or unfinished
work accurately, even when the root has produced a plausible answer. No target Session
count or prescribed workflow takes precedence over a correct, timely result.

