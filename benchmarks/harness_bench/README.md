# LSR × Harness-Bench

This is a thin adapter for the official `standard274` suite at commit
`b8d89634c6f445fcc68ceb6744a59bef6cdf4863`. It does not solve tasks or expose
task tests, graders, references, other trials, or provider secrets to LSR.

Current validation: the official 274-package content lock is verified; 24 pilot
tasks are frozen, with four separate development tasks. Docker 29.1.3 runs in the
D:-backed WSL distro RathFlow-Local. Linux sandbox checks, the unchanged official
Grader pipeline, and real development smoke have run. The authorized study is
**single_session versus multi_session**, with autonomous optional delegation,
not a runtime version comparison. The two aliases use the same native base
runtime; only delegation and parallel_sessions are disabled for single_session.
Tools remain parallel in both. All multi_session assignments remain in the
primary analysis even when the model chooses one session; actual use is reported.
Legacy profile experiments were cancelled and are excluded from this study.
Linux results live in `/opt/lsr-evaluation/workspace/evaluation-sessions`; exported
evidence is under `D:/LSR/evaluation-linux`. Mock artifacts are never ability evidence.

```powershell
.\scripts\harness_bench_wsl.ps1 smoke --output evaluation-sessions --profiles single_session,multi_session --provider openai --model deepseek-v4-flash --budget /mnt/d/LSR/evaluation-linux/budget.sessions-smoke.json
.\scripts\harness_bench_wsl.ps1 run --output evaluation-sessions --profiles single_session,multi_session --provider openai --model deepseek-v4-flash --budget /mnt/d/LSR/evaluation-linux/budget.sessions.json
```

These commands require the validated immutable image, host-only staged key and
explicit real-model authorization. Do not rerun completed trials; use saved records.

## Install and pin

Run from the project root. Keep downloads and caches on D:. The adapter uses
the existing project virtual environment; install `.[evaluation]` when setting
up a new environment. `requirements-evaluation.lock.txt` records this validation
environment. Upstream source stays in `.cache`, outside LSR core source.

PowerShell download, without modifying the upstream repository:

```powershell
$hbCommit = 'b8d89634c6f445fcc68ceb6744a59bef6cdf4863'
$hbCache = 'D:\LSR\.cache\harness-bench'
New-Item -ItemType Directory -Force $hbCache | Out-Null
Invoke-WebRequest "https://codeload.github.com/Qihoo360/harness-bench/zip/$hbCommit" -OutFile "$hbCache\upstream.zip"
Expand-Archive "$hbCache\upstream.zip" $hbCache
$hb = "$hbCache\harness-bench-$hbCommit"
.\.venv\Scripts\python.exe -m benchmarks.harness_bench prepare --checkout $hb
.\.venv\Scripts\python.exe -m benchmarks.harness_bench select --checkout $hb --tasks 24 --seed 42
```

`prepare` runs the official task-set-lock verifier, fingerprints the runner,
and records unknown image/Git identities as null. This workspace has no Git
metadata; source hashes and per-protocol source snapshots provide local runtime
identity. The pinned checkout has no top-level LICENSE; no upstream task or
evaluator source is copied into this package or distributed with the adapter.

The adapter deliberately supports this commit only. Review the upstream
protocol before changing the pin; do not merely update the SHA. The official
repository has changed since the paper's earlier 106-task description.

## Offline validation

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.\.venv\Scripts\python.exe -m pytest -p pytest_asyncio.plugin -q tests benchmarks/harness_bench/tests --basetemp=.lsr/hb-tests
.\.venv\Scripts\python.exe -m benchmarks.harness_bench validate
.\.venv\Scripts\python.exe -m benchmarks.harness_bench smoke --profiles single_session,multi_session
.\.venv\Scripts\python.exe -m benchmarks.harness_bench analyze
.\.venv\Scripts\python.exe -m benchmarks.harness_bench report
```

Windows asyncio uses local networking primitives; the execution sandbox used
for development stalled these tests, while the same offline suite completed
outside that sandbox. No provider calls are needed for the commands above.

The mock provider only lists the public workspace and creates an explicitly
labelled adapter-probe artifact. It does not attempt to solve the task. A
separate small arithmetic grader fixture evaluates durable files in a process
and calls the pinned upstream `score_workspace_from_cases` contract. Complete,
partial and malformed outputs are tested; these fixture scores are not
Harness-Bench task results. Separate Linux OCI/Grader validation has now passed.

## Official OCI integration

The upstream runner provides an OCI execution contract in
`tools/harness_runtime.py`, but no documented public registration CLI for
arbitrary harnesses. `upstream.py` registers an `lsr` HarnessSpec in memory,
overrides only configuration rendering, and wraps grader/container calls to
record separate timings. It invokes the unchanged official `main()`. Task
initialization, environment hooks, workspace capture, mutation/safety checks,
per-trial ModelBudgetProxy, provider transaction/trajectory/usage records,
timeouts, grading and result writing stay in the official controller. No
monkeypatch changes task or grading behavior. The original result.json is
retained and mapped by `grading.py`.

The LSR image contains only runtime/adapter source, dependencies and the public
task toolchain. Hidden task packages and grader source are not in its build
context layers. Build on a Linux Docker host with BuildKit named contexts:

```bash
HB=/absolute/path/to/harness-bench-b8d89634c6f445fcc68ceb6744a59bef6cdf4863
docker build --build-context upstream="$HB" -f benchmarks/harness_bench/docker/Dockerfile -t lsr-harness:validation .
docker image inspect lsr-harness:validation --format '{{.Id}}'
```

For a registry image, pin its repository digest (`name@sha256:...`) in the
authorized budget. Do not use a mutable tag. The official controller builds
its pinned grader/stager images separately; first pull/build is not latency
evidence. Retain Docker IDs/digests, model-service identity, hardware and
dependency lock with the result.

Before model calls, test the task subprocess sandbox in the image. It denies
network sockets, harness state/trace/config access, process inspection and
filesystem escape, while allowing current-task workspace writes. Landlock
and libseccomp are required; absence causes failure, not a fallback to host
execution. Example standalone validation:

```bash
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges:true \
  --user 1000:1000 --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --tmpfs /workspace:rw,uid=1000,gid=1000 --tmpfs /runtime:rw,uid=1000,gid=1000 \
  --tmpfs /state:rw,uid=1000,gid=1000 --tmpfs /trace:rw,uid=1000,gid=1000 \
  --entrypoint python lsr-harness:validation -m benchmarks.harness_bench.sandbox_check
```

Save the JSON and image digest as evidence before setting
`linux_tool_sandbox_verified=true`. This is a development preflight assertion,
not a certification. The OCI/container path cannot be claimed validated until
this command and a real development smoke succeed on the target host.

## Authorized real smoke and pilot

Copy `budget.real.example.json` to a user-controlled file. The example does
**not** authorize execution. Set a provider/model explicitly, a frozen
`model_service_id` from upstream `tools/freeze_model_service.py`, endpoint,
immutable LSR image, settings, task/repetition/trial caps, total/per-task token
caps and timeout. Set `authorization.enabled=true` only with an actual budget
authorization. Local endpoints use `--provider local`; paid endpoints use
`--provider openai` plus a controller-only key file and positive finite total
and per-task cost caps, pricing source/date, and input/output/cache rates.
Provider secrets are injected only by the trusted upstream proxy.

```powershell
# New real output directory: separate from all development/mock evidence.
.\.venv\Scripts\python.exe -m benchmarks.harness_bench prepare --output evaluation-real
.\.venv\Scripts\python.exe -m benchmarks.harness_bench select --output evaluation-real --tasks 24 --seed 42
.\.venv\Scripts\python.exe -m benchmarks.harness_bench smoke --output evaluation-real --provider local --model EXPLICIT_MODEL --budget D:\LSR\authorized-budget.json --profiles single_session,multi_session --dry-run
# Remove --dry-run only after validating Docker, sandbox and authorization.
.\.venv\Scripts\python.exe -m benchmarks.harness_bench smoke --output evaluation-real --provider local --model EXPLICIT_MODEL --budget D:\LSR\authorized-budget.json --profiles single_session,multi_session
.\.venv\Scripts\python.exe -m benchmarks.harness_bench run --output evaluation-real --profiles single_session,multi_session --manifest evaluation-real/task_manifest.json --repetitions 1 --workers 1 --provider local --model EXPLICIT_MODEL --budget D:\LSR\authorized-budget.json --dry-run
```

Use `--resume` for an identical protocol. Every attempt directory is unique;
completed, failure-free records may be reused only with identical source,
tasks, settings and budget. Failed attempts are preserved and not automatically
retried. A new intentional attempt needs a separate experiment directory and
must be reported, not substituted into an old attempt's artifacts.

The scheduler interleaves configurations within tasks with a fixed seed.
`max_tasks` is an explicit manifest prefix cap; use 24 for the full pilot.
It refuses to truncate an unbalanced cohort at a trial cap. Sum of all
per-task reservations must fit the experiment-wide budget. Each request also
reserves declared context ceiling plus max output against one shared meter
across every child and retry. Unknown usage retains that reservation. Paid
cost reservations use the maximum supplied token rate. The endpoint must
actually enforce the declared context ceiling; provide a correct ceiling.
Child model overrides outside the authorized model are denied by agent policy.

## Evidence and interpretation

`evaluation/` contains frozen benchmark/task/environment/protocol manifests,
active session conditions plus legacy compatibility configurations, unique trial directories, JSON records,
append-only raw-result journal, original official records (for real trials),
usage/trace/artifact exports, CSV aggregates, paired comparisons, bootstrap
statistics, figures and reports. Source snapshots accompany new protocols.
The first development probe batch predates source-snapshot export and retains
its source hash; it is plumbing evidence only.

Official scores are continuous, not accuracy. Official task success also
requires all core cases; score≥0.8 is reported separately. Timeout/model-error
workspaces receive official partial credit; infrastructure-unscorable trials
are listed separately and never silently dropped. Speedup requires mutually
threshold-solved completed trials; fast failure is not improvement. Unknown
metrics use null. Mock tokens are estimates, never actual provider billing.

Task-cluster bootstrap averages repetitions within task and resamples tasks.
Single/multi-session mean-score difference and paired threshold-qualified
speedup are primary; actual delegation frequency is reported descriptively.
The quality margin is 0.02. A positive
one-sided lower bound above −0.02 is required, with main-study coverage and
complete pairing; insignificant differences do not prove equivalence. Legacy
native profiles remain available for compatibility but are not this study's axis.

`trace_export.render()` exports active run intervals and the observed graph.
`provider_intervals()` uses official HTTP transaction timestamps for transport
concurrency. Runtime LLM rounds are labelled separately because they can
include backoff/admission. No nested span sum is presented as resource
utilization. Transfer bytes, unnecessary polling, aggregation, exact quota
wait and other unobservable quantities remain null.

No runtime cognition, skills or task-specific workflows were tuned using
formal benchmark scores. Linux boundary and provider telemetry validation passed;
the frozen session study proceeds through real development Smoke and the paired
pilot. Only after that should performance-driven changes be
evaluated on separate development tasks and confirmed on untouched tasks.
