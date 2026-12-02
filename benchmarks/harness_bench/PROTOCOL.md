# Protocol bridge audit

## Active session experiment

The user selected **single session versus autonomous multi session**, allowing
the model to choose one session. The active aliases are `single_session` and
`multi_session`, both mapped to the same current native runtime. Only delegation
and parallel session execution are disabled in the single condition. Instructions,
skills, external tool parallelism, model settings and aggregate task budgets are
identical. Session RPC availability is an intentional treatment difference.
Version-profile comparisons are cancelled and excluded from this experiment.

The primary analysis is intention-to-treat over every assigned task/condition,
with actual executed session counts and delegation frequency reported separately.
No forced splitting, adapter planner, task routing, or score-based exclusion is
allowed. Independent formal tasks are frozen at 24 (six per family), one repeat
per condition. Four real Smoke attempts use two disjoint development tasks.
An experiment-level token reservation of 24M covers 48 formal trials; a separate
2M reservation covers Smoke. Unverified planning rates never become API invoices.
Task environment preparation is enabled through the official runner flag.
Rootful Docker is transitional; seven sandbox checks and a synthetic official
OCI/Grader pipeline passed on the active image before any new real model call.

Pinned source: [official repository](https://github.com/Qihoo360/harness-bench/tree/b8d89634c6f445fcc68ceb6744a59bef6cdf4863).

| Boundary | Pinned official implementation | LSR integration |
|---|---|---|
| Task selection | `catalog/release.yaml`, `standard274.yaml`, release-v1 content lock | Official lock verifier; taxonomy stratification; immutable manifest |
| Task definition | `BenchmarkTask`, `load_benchmark_tasks` | Pass selected public task IDs to unmodified runner |
| Initial workspace | `stage_workspace_seed`, hooks, mutation baseline | Official lifecycle; mock copies public workspace only |
| Instruction | `render_prompt`, OCI `/run/harness/prompt.txt` | Exact rendered text to fresh `TaskAPI.submit` |
| Harness registration | `HarnessSpec`/`SPECS` internal OCI table | In-memory LSR registration; not a claimed public plugin API |
| Harness config | `render_harness_config` | LSR Settings JSON; same external task tools across profiles |
| Isolation | `run_contract_round` | Official non-root, read-only rootfs, dropped capabilities, current mounts, CPU/memory/PID limits |
| Terminal | Native harness responsibility | Current-task only; Linux Landlock filesystem and seccomp network/process restrictions; fail closed |
| Provider | Per-trial `ModelBudgetProxy` | All sessions use same proxy; key stays in trusted host; original transactions retained |
| Budget | Official max turns/output and sampling/reasoning policy | Native root ancestry plus shared HTTP token/cost reservation across all children/retries |
| Completion | OCI process termination, then frozen workspace | Await all funded descendants; export artifacts before latency ends |
| Timeout/model error | Final intact workspace graded | Preserve official outcome and censoring; no automatic score zero |
| Grade | `run_grader`, hidden `/hidden`, read-only `/workspace`, network none | Original grader invocation unchanged; wrapper measures grading time |
| Scores | `oracle.outcome_score`, cases, failed gates, core-case success | Preserve continuous score, official success, full credit and supplemental ≥0.8 independently |
| Provider accounting | `transactions.jsonl`, `trajectory.jsonl`, session summary | Authoritative full-trial usage; partial coverage yields null totals |
| Result | Official per-task `result.json` and oracle evidence | Original retained; compatible adapter JSON adds runtime/experiment identities |

The controller wrapper also measures agent container elapsed time. It does
not replace official setup, scoring, mutation checks, retries, task hooks or
provider tracing. OCI trace completeness is not claimed through the upstream
harness-native validator: `trace_complete=False` is explicit; native LSR trace
analysis and authoritative provider trace are retained separately.

Task-family labels come from `task_taxonomy_v3.json`, not older domain names.
Pre-outcome exclusions: outside the four requested categories, task hooks,
custom/non-shared environments, network services, multiple prompt rounds and
semantic-judge configuration. All reasons remain in task_manifest.json. This
restricts generalization and is not a claim that excluded tasks are impossible
for LSR. Six tasks per category are frozen before any formal model outputs.

The fixture grader is an independent small test over signed amounts and a
durable receipt. It calls the real public upstream case-scoring contract,
while no official benchmark task evaluator or solution enters the model.
Passing this fixture alone is not validation of the Linux grader image. Separate
OCI, sandbox and official Grader validation has now passed on the D:-backed WSL host.

LLM round spans, transport requests, run activity and tool activity are distinct.
Admission queue time mixes quota/capacity and is labelled as such. Unknown
coordination quantities remain null. An observed critical path is not an
optimal dependency graph. Arbitrary shell commands serialize on a task-wide
write lock; read/write file tools use canonical paths for conflict control.

Legacy compatibility only (not the active study): V1 is the current runtime's V1-compatible profile. The historical 0.1.2 archive
is preserved and untouched, but is not invoked by this adapter. Any D/E
interpretation therefore applies to the disclosed feature-profile contrast,
not an undisclosed historical reconstruction.
