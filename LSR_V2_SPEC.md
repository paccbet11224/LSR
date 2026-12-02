# LSR V2 — High-performance LLM-native Multi-session Agent Runtime

## 1. Role and Mission

你是一名资深 AI Infrastructure Engineer、Agent Runtime Architect、Concurrent Systems Engineer 和 Python Software Engineer。

你的任务是实际构建一个完整、可靠、高性能、可测试的 LLM-native Session Runtime V2，简称 LSR V2。

项目定位：

An intent-driven, session-centric, highly concurrent agent runtime with LLM-native orchestration, composable session primitives, isolated execution contexts, and quality-aware parallel execution.

项目的核心目标不是最大化 Session 数量，而是：

**Maximum Useful Parallelism under Quality and Resource Constraints.**

在尽可能保持任务执行质量的前提下，降低复杂任务的端到端延迟，减少不必要的 LLM 调用、同步等待、上下文传输和任务协调开销。

你需要直接在当前项目目录中创建、修改、运行和测试代码，而不是仅仅提供架构建议或伪代码。

---

## 2. Initial Repository Assessment

首先检查：

- 当前项目目录。
- README 与架构文档。
- 已实现的 Agent、Session、Run 和 Runtime。
- 已有 Session RPC。
- 已有 Skills。
- 已有并发执行机制。
- 数据库 Schema。
- Provider 和 Tool Registry。
- 已有测试及测试结果。

如果项目已有 LSR V1：

- 保留已有可用功能。
- 优先进行增量升级。
- 不无理由重写整个项目。
- 保存 V1 的可复现基线配置和版本信息。
- 记录 V1 原本已经具备的能力，不得人为削弱 V1 以夸大 V2 的收益。

如果当前目录为空：

- 根据本规范实现完整的基础 Runtime。
- 同时实现 V1-compatible 与 V2-optimized 执行配置。
- 明确 V1-compatible 是重建基线，不是历史版本。

完成检查后自行制定实施计划，然后持续执行，直到完成实际实现和验证。

不需要在每一个阶段等待用户确认。

---

## 3. Non-negotiable Architecture Philosophy

整个项目必须遵循：

Thin Harness + Intelligent LLM + Session Primitives + Skills + Efficient Runtime.

### 3.1 LLM as Orchestrator

LLM 负责所有主要认知决策：

- Intent recognition。
- Semantic session routing。
- Session reuse。
- Task decomposition。
- Dependency discovery。
- Parallelization strategy。
- Delegation granularity。
- Result integration。
- Semantic verification。
- Adaptive replanning。

不要在 Harness 中重新实现模型本身已经具备的智能。

### 3.2 Session as Isolation Boundary

Session 是上下文、状态、执行生命周期和资源访问的隔离边界。

Session 不是 Agent 的核心认知边界。

同一个 Agent 可以拥有多个独立 Session，同时共享经过授权的长期记忆、公共约束和执行成果。

### 3.3 Skills as Procedural Knowledge

Skills 应描述工作方法、启发式策略和经验。

Skills 不应成为固定 Workflow。

模型可以自主判断是否以及如何使用这些策略。

### 3.4 RPC as Composable System Calls

RPC 应提供少量、通用、可靠、可组合的系统操作原语。

LLM 通过 RPC 表达其执行意图。

Harness 负责可靠执行合法操作。

### 3.5 Mechanism and Policy Separation

Policy 由 LLM 与 Skills 决定。

Mechanism 由 Runtime 与 Harness 实现。

LLM 决定：

- 是否创建 Session。
- 创建多少 Session。
- 如何拆解。
- 哪些工作可以并行。
- 哪些结果需要等待。
- 是否需要验证。

Harness 决定：

- 请求是否有权限。
- 是否有足够资源。
- 何时能够实际启动。
- 如何实现状态一致性。
- 如何防止死锁。
- 如何执行取消与恢复。
- 如何保证预算和资源限制。

核心原则：

Soft rules belong to Skills.

Hard constraints belong to Harness.

---

## 4. Anti-goals

不得为了实现并行而引入以下不必要架构：

- 固定 Intent Classification Pipeline。
- 每次请求都必须经过的 Intent Router LLM。
- 强制 Task Planner。
- 固定 Plan-Execute-Reflect Pipeline。
- 强制性任务拆解。
- 强制性的多 Agent Review。
- 固定角色拓扑。
- 复杂的 Multi-agent Role Framework。
- 全量预生成 Task DAG。
- 每种 Session 使用不同的 Agent Loop。
- 为所有任务预先指定执行步骤。
- 每轮执行都必须总结 Memory。
- 默认将全部 Session 历史注入 Context。
- 不必要的微服务。
- 为简单调度引入完整分布式 Workflow Engine。
- 将 LangGraph、LangChain、AutoGen 或 CrewAI 作为核心 Runtime 的必要依赖。

允许实现轻量级依赖图、等待图和确定性调度算法。

这些属于执行机制，不属于固定认知 Workflow。

---

## 5. Target Architecture

    User / Channels
           |
           v
    Agent Identity / Policy / Memory
           |
           v
    Main Session / LLM
           |
           +-- Orchestration Skill
           +-- Parallelism Skill
           +-- Context Management Skill
           +-- Verification Skill
           |
           v
    Composable Session RPC
           |
           +-- list / inspect
           +-- spawn / spawn_batch
           +-- send
           +-- wait
           +-- cancel / suspend / resume
           +-- artifact / memory
           |
           v
    Asynchronous Execution Coordinator
           |
           +-- Ready Queue
           +-- Dependency Wakeup
           +-- Non-blocking Wait
           +-- Rate Limit Control
           +-- Priority / Fairness
           +-- Budget Accounting
           |
       +---+--------+--------+
       |            |        |
    Session A    Session B  Session C
    Local State  Local State
    Context      Context
    Agent Loop   Agent Loop
       |            |
    Parallel     Parallel
    Tool Calls   Tool Calls
       |
       v
    Shared Infrastructure
    Memory / Artifacts / Events / Persistence
    LLM Gateway / Tools / Workspace / Sandbox

整个系统只允许存在一套通用 Agent Loop。

Main Session、Root Session、Child Session 和临时 Control Session 使用相同执行引擎。

区别仅来自目标、上下文、权限、Skills 和预算。

---

## 6. Core Domain Model

保留以下最小核心抽象。

### Agent

长期存在的逻辑管理主体。

包含：

- Identity。
- Instructions。
- Default Model。
- Default Skills。
- Policies。
- Memory Namespace。
- Channels。
- Session References。
- Resource Configuration。

### Session

持久化、可恢复的独立执行空间。

包含：

- Session ID。
- Agent ID。
- Parent Session ID。
- Objective。
- Summary。
- Session Instructions。
- History References。
- Workspace Namespace。
- Enabled Skills。
- Tool Permissions。
- Resource Budget。
- Lifecycle State。

Session 不等于一次 LLM 请求，也不等于永久运行的进程。

### Run

Session 的一次具体执行实例。

包含：

- Run ID。
- Session ID。
- Input。
- Status。
- Deadline。
- Usage。
- Dependencies。
- Checkpoint。
- Pending Tool Calls。
- Result。
- Artifact References。

同一个 Session 可以拥有多个顺序执行的 Run。

### Context

一次 LLM 推理的实际输入。

Context 应动态构建，包含必要的：

- Agent Instructions。
- Session Objective。
- Current Input。
- Relevant History。
- Selected Memory。
- Loaded Skills。
- Dependency Results。
- Tool Definitions。

Context 不是 Session 全量历史。

### Artifact

可供其他 Session 使用的结构化执行成果。

应支持：

- 不可变版本。
- Content Hash。
- Producer Run。
- Producer Session。
- Provenance。
- Metadata。
- Access Control。

### Runtime

实际执行 Agent Loop 的引擎。

不负责预先规定认知流程。

### 不必要的抽象

MVP 不要求独立 Task 类、Task Planner 或完整 Workflow 对象。

Run、Delegation Contract 与显式依赖关系应足以表达当前需求。

---

## 7. Three-level Parallelism

LSR V2 必须支持三个相互独立的并行层级。

### 7.1 Request-level Parallelism

多个独立用户请求可以同时执行。

一个长时间运行的任务不得阻塞新的用户交互。

### 7.2 Session-level Parallelism

LLM 可以将相对独立的复杂推理任务分配给多个 Session 并发执行。

例如：

- 并行研究多个技术方案。
- 并行分析多个独立代码模块。
- 并行验证不同结论。
- 并行处理不同文档。

### 7.3 Tool-level Parallelism

同一轮 LLM Response 中，相互独立且允许并发的 Tool Calls 应能够并行执行。

例如：

- 同时读取多个文件。
- 同时执行多个只读查询。
- 同时读取多个 Artifact。
- 同时获取多个独立数据源。

简单 I/O 操作应优先使用 Tool-level Parallelism，而不是创建额外 Session。

---

## 8. P0 — Mandatory Performance Features

以下功能必须完整实现并通过测试。

### 8.1 Batch Session Spawn

实现：

- session.spawn
- session.spawn_batch

spawn_batch 应允许在一次 LLM Tool Call 中创建多个独立 Session。

每个请求项支持：

    client_ref
    title
    objective
    context
    constraints
    expected_output
    artifact_refs
    requested_tools
    skills
    budget
    depends_on

示例：

    session.spawn_batch([
        {
            "client_ref": "research_a",
            "objective": "Research architecture A"
        },
        {
            "client_ref": "research_b",
            "objective": "Research architecture B"
        },
        {
            "client_ref": "research_c",
            "objective": "Research architecture C"
        }
    ])

返回：

- Batch ID。
- 每个 client_ref 对应的 Session ID。
- 每个 Run ID。
- Effective Budget。
- Effective Permissions。
- Initial Status。

要求：

- 非阻塞返回。
- 不等待 Child Run 完成。
- 在一个事务内完成必要的权限检查、预算预留及创建。
- 默认采用明确的 all-or-nothing admission 语义。
- 支持幂等性。
- 相同 Idempotency Key 与不同请求内容应报冲突。
- 创建完成并持久化后立即通知调度器。
- 不因等待下一轮父 Session 推理而推迟 Child Run 启动。

允许同一轮模型响应中的多个 session.spawn 调用获得类似并行收益。

不要为了使用 spawn_batch 而强制模型批量拆解所有任务。

### 8.2 Work-conserving Scheduler

实现轻量级异步 Execution Coordinator。

基本原则：

只要存在合法的 Ready Run、资源许可且不存在阻塞条件，调度器就不应该无故闲置资源。

至少支持：

- Ready Queue。
- Run Admission。
- Dependency Conditions。
- Run Dispatch。
- Event-driven Wakeup。
- Cancellation。
- Timeout。
- Resource Limits。
- Fairness。

不得使用一个 Semaphore 覆盖整个 Session 生命周期。

分别控制：

- max_concurrent_runs。
- max_concurrent_llm_calls。
- max_concurrent_tool_calls。
- max_active_sessions。
- max_queued_runs。
- max_session_depth。

应明确区分：

- Session 存在。
- Run 排队。
- Run 正在执行。
- Run 等待子任务。
- LLM API 请求正在进行。
- Tool 正在执行。

调度器不负责理解任务语义。

### 8.3 Non-blocking Wait

实现：

    session.wait(
        run_ids,
        mode="all" | "any",
        timeout_seconds
    )

要求：

- 使用 Run ID，避免 Session 多次执行产生歧义。
- 等待中的 Run 释放执行 Worker 许可。
- 不持有 LLM API 并发许可。
- 不持有通用 Tool Execution 许可。
- 不持有数据库事务。
- 不通过高频轮询实现。
- 通过完成事件和持久化状态进行唤醒。
- 支持超时与取消。
- 支持部分完成结果。
- 持久化等待条件。
- 支持 Runtime 重启后的恢复。

在 Agent Loop 中，wait 应能够形成可持久化的 suspension boundary。

不要简单地在持有 Worker Semaphore 的协程内部 await 子 Session。

对于同时包含 wait 与其他 Tool Calls 的模型响应，必须明确定义工具批次的完成和恢复语义，不得丢失 Tool Result 或重复执行已经完成的调用。

必须检测：

- 自等待。
- 循环等待。
- 祖先与后代之间的死锁。
- 等待同一个 Session 中被 Single Writer 阻塞的后续 Run。

等待图与显式依赖图应共同参与必要的循环检测。

### 8.4 Parallel Tool Execution

同一轮模型输出中的 Tool Calls，根据工具属性进行安全并行。

工具必须声明：

- side_effect_class。
- concurrency_safe。
- resource_access。
- timeout。
- permissions。

至少区分：

    READ_ONLY
    IDEMPOTENT_WRITE
    NON_IDEMPOTENT_WRITE

并行执行策略：

- 无冲突的只读操作可以并行。
- 明确操作不同资源的安全写操作可以并行。
- 同一可变资源上的冲突操作必须进行协调。
- 未知资源访问范围的写操作默认保守执行。
- 不得简单地对全部 Tool Calls 使用 asyncio.gather。

Tool Results 应保持 Provider 协议需要的稳定顺序，并正确关联 Tool Call ID。

对于并行 Tool Calls：

- 一个普通工具错误不应自动取消全部无关工具。
- 必须支持单工具超时。
- 必须记录独立的耗时。
- 必须正确传播用户取消。

Session 管理类 RPC 不应因为普通 I/O Tool 的并发容量耗尽而永久无法执行。

### 8.5 Rate Limit-aware LLM Gateway

实现统一 LLM Gateway。

至少支持：

- Provider-level concurrency limits。
- RPM limits。
- TPM limits。
- Request timeout。
- Bounded retries。
- Exponential backoff。
- Jitter。
- Retry-After（Provider 支持时）。
- Provider usage accounting。
- Queue duration tracking。

限流应尽可能在发送请求前完成，而不是依赖大量 429 错误进行被动控制。

合理估算输入 Token，并预留输出 Token。

调用后使用真实 Provider Usage 结算。

区分：

- Estimated Tokens。
- Reserved Tokens。
- Actual Tokens。
- Cached Tokens（Provider 提供时）。

速率限制与资源预算必须在所有 Child Sessions 之间统一管理。

禁止每个 Session 单独认为自己拥有全部 Provider 配额。

MVP 支持配置式静态限流，不需要复杂的自适应吞吐控制算法。

### 8.6 Interactive Responsiveness

长任务不能阻塞整个 Channel。

当 Main Session 正在等待或执行时：

- 持久化新用户输入。
- 保持用户请求的 correlation ID。
- 允许统一 Runtime 中的轻量 Control Run 或 Control Session 处理新输入。
- 让 LLM 自主判断新输入是独立任务、补充需求、状态查询还是取消操作。
- 通过 RPC 转发到正确的 Session。
- 遵守 Single Writer per Session。

不得为即时响应而让多个 Run 无控制地修改同一 Session 历史。

用户可见回复必须正确对应原始请求。

### 8.7 Parallelism Skill

实现内置 Parallelism Skill。

详细内容见后续章节。

---

## 9. P1 — Dependency and Coordination Optimization

以下能力也是 V2 交付范围，但应在 P0 稳定后实现。

### 9.1 Declarative Dependency Primitives

扩展 session.spawn 和 session.spawn_batch。

支持：

    depends_on: list[RunRef]

示例：

    session.spawn(
        objective="Implement API according to database schema",
        depends_on=[database_run_id]
    )

语义：

- 默认在所有依赖 Run 成功后自动进入 Ready Queue。
- 不需要父 Session 再调用 LLM 检查状态。
- 下游 Session 可以读取经授权的依赖 Artifact。
- 依赖失败时不得静默启动。
- 记录 DependencyFailed 等明确状态或错误。
- 允许调用者显式选择是否接受部分失败结果。
- 防止循环依赖。
- 支持持久化与恢复。

spawn_batch 支持通过 client_ref 声明同批任务之间的依赖。

例如：

    A: database design
    B: API implementation, depends_on A
    C: security review
    D: integration tests, depends_on B and C

依赖关系由 LLM 声明。

Harness 只负责验证与执行，不负责自动推断全部任务依赖。

该机制不等于完整 Workflow Engine。

### 9.2 Eager Execution

合法且已经 Ready 的任务应尽早开始执行。

不要等待父 Session：

- 完成全部规划。
- 创建所有潜在子任务。
- 进入下一轮 LLM 推理。
- 主动轮询子任务状态。

对于同一批创建请求，在事务成功提交后立即调度已就绪 Run。

MVP 不要求在模型尚未完成整个 Tool Call 参数输出时执行。

不得执行未完整接收、未校验的 Streaming Tool Arguments。

### 9.3 Fine-grained Synchronization

支持根据真实依赖等待必要结果。

如果 Task D 只依赖 Task A，就不应该等待 B、C 完成。

应通过：

- depends_on。
- wait(all)。
- wait(any)。
- Artifact References。

实现细粒度协调。

不要将所有 Child Sessions 强制放在同一个 Barrier 后面。

### 9.4 Direct Session Collaboration

允许 Child Session 在明确权限范围内直接：

- 向其他 Session 发送消息。
- 创建后续 Child Session。
- 等待依赖 Run。
- 读取相关 Artifact。
- 保存执行成果。

不要求所有通信通过 Main Session 中转。

Session 之间的访问权限必须由程序检查。

直接协作不得成为权限提升或预算逃逸的途径。

### 9.5 Lightweight Delegation Contract

提供轻量结构化委派信息。

建议字段：

    objective
    global_objective
    constraints
    expected_output
    acceptance_criteria
    input_artifacts
    depends_on
    priority_hint
    budget

除核心 objective 外，其他字段根据任务需要选择。

不要强制 LLM 为简单任务填写大量无意义字段。

优先保证：

- 必要公共约束得到保留。
- 子任务目标明确。
- 成果能够被下游消费。
- 重要结果可验证。

### 9.6 Priority and Fairness

支持少量明确的调度优先级，例如：

- Interactive。
- Normal。
- Background。

LLM 可以提供 priority_hint，但不能自行突破系统限制。

应实现基本 Aging 或其他简洁的防饥饿策略。

避免某个拥有大量 Child Sessions 的任务长期独占全部执行资源。

对显式依赖链中的解阻塞任务，可以进行有限优先级提升。

不要假设 LLM 提供的耗时估计一定准确。

不需要实现复杂的全局最优调度器。

---

## 10. P2 — Deferred Optimizations

以下能力不是本次交付的强制功能：

- Adaptive Model Selection。
- Streaming Tool Dispatch。
- Adaptive Concurrency。
- Speculative Execution。
- Distributed Workers。
- Automatic Learned Scheduling Policy。
- Cross-provider Dynamic Model Routing。
- Predictive Critical Path Scheduling。

如果实现其中任何功能，必须：

- 具有独立 Feature Flag。
- 不破坏 V1/V2 对照实验。
- 不改变默认基础模型。
- 具备实际测试。
- 记录设计理由。

优先交付可靠的 P0/P1，而不是增加大量未经验证的高级机制。

---

## 11. Built-in Parallelism Skill

创建实际文件：

skills/parallelism/SKILL.md

应包含合法的 Skill Metadata，并完整表达以下指导内容。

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

---

## 12. Context Efficiency

Context Builder must:

- Dynamically assemble inference input.
- Preserve current instructions and objectives.
- Preserve important constraints.
- Preserve complete Tool Call / Tool Result groups.
- Include only relevant history.
- Load Skills progressively.
- Retrieve Memory on demand.
- Retrieve Artifact content on demand.
- Enforce context budget.
- Preserve original persisted history.

Child Sessions must not automatically inherit all Parent Messages.

Prefer:

- Compact task instructions.
- Essential global constraints.
- Relevant memory.
- Artifact references.
- Explicit dependency results.

Do not add mandatory summarization LLM calls to every execution step.

When Provider supports prompt caching:

- Keep stable prompt prefixes where practical.
- Record cached-token information when available.
- Do not claim cache effectiveness without measured evidence.

---

## 13. Shared Resources and Workspace Isolation

Session-level context isolation does not imply OS-level sandbox isolation.

Implement:

- Per-session logical workspace namespaces.
- Explicit shared workspace grants.
- Artifact access control.
- Resource conflict management.
- Path traversal protection.
- Symlink escape protection.
- File size limits.

For coding tasks:

- Use separate workspaces or Git Worktrees where appropriate.
- Allow explicitly authorized shared workspaces.
- Coordinate conflicting writes.
- Preserve common interfaces.
- Validate integrated results.

Unknown resource access patterns must be handled conservatively.

The same mutable file or repository must not be modified concurrently without an explicit safe coordination strategy.

Terminal access is disabled by default outside a trusted sandbox.

Do not describe an ordinary local directory or subprocess as a security sandbox.

---

## 14. Execution State and Persistence

Retain or implement a persistent State Store.

Default stack:

- Python 3.12+。
- asyncio。
- SQLite。
- Typed configuration。
- OpenAI-compatible Provider。
- Mock Provider。
- pytest / pytest-asyncio。

If existing project has an equivalent reliable implementation, do not rewrite it merely to match these defaults.

Session Status:

    ACTIVE
    SUSPENDED
    ARCHIVED

Run Status:

    QUEUED
    RUNNING
    WAITING
    SUSPENDED
    SUCCEEDED
    FAILED
    CANCELLED
    INTERRUPTED

Represent dependency-blocked Runs explicitly, either through a separate status or persisted readiness metadata.

Requirements:

- Validated state transitions。
- Single Writer per Session。
- Atomic budget reservation。
- Durable Run creation。
- Durable Tool Call records。
- Durable Wait Conditions。
- Durable Dependency Conditions。
- Checkpoint。
- Event-driven recovery。
- Transactionally consistent critical state changes。

Never hold a database transaction while waiting for network or LLM responses.

The initial implementation targets a single Runtime process.

Do not claim distributed execution guarantees without implementing distributed coordination.

---

## 15. Budget and Safety Enforcement

All limits must be enforced by code.

Required limits:

- Maximum active sessions。
- Maximum queued runs。
- Maximum concurrent runs。
- Maximum LLM requests。
- Maximum concurrent tools。
- Maximum delegation depth。
- Maximum child sessions。
- Maximum steps。
- Maximum tool calls。
- Token budget。
- Execution deadline。

Child Sessions inherit only authorized capabilities.

Aggregate reservations must prevent concurrent children from independently consuming the same remaining budget.

Budget must include delegated work, not merely the Parent Session's own Token Usage.

RPC caller identity must be injected by Runtime.

Never trust caller identity fields generated by the model.

Side-effectful tool operations require:

- Explicit classification。
- Persistent invocation records。
- Idempotency where supported。
- Safe retry behavior。
- Clear uncertain-outcome handling。

Do not automatically replay an external non-idempotent action whose previous result is unknown.

---

## 16. Failure Recovery

Implement recovery for:

- Queued Runs。
- Interrupted Runs。
- Waiting Runs。
- Dependency-blocked Runs。
- Persisted tool batches。
- Child Session creation。
- Budget reservations。

Recovery requirements:

- Do not recreate successfully persisted children.
- Do not repeat completed Tool Calls.
- Restore pending dependencies.
- Restore waiting conditions.
- Reconcile reservations.
- Detect uncertain external side effects.
- Resume only when safe.
- Record recovery events.

Cancellation must:

- Stop new work admission for the target Run.
- Cancel active operations where possible.
- Release resources.
- Notify affected waiters and dependent Runs.
- Preserve relevant history and artifacts.

Support explicit cascade cancellation.

Do not imply that cancellation automatically reverses external actions.

---

## 17. Observability and Execution Trace

V2 must expose enough evidence to explain actual performance.

Every relevant operation must be traceable by:

- Agent ID。
- Session ID。
- Run ID。
- Parent Run ID。
- Correlation ID。
- Tool Call ID。
- Dependency ID。
- Timestamp。
- Duration。

Track:

- Request arrival。
- First LLM request。
- Session creation。
- Run queued。
- Run ready。
- Run started。
- Run waiting。
- Run resumed。
- Run completed。
- LLM request start and end。
- Tool call start and end。
- Rate-limit waiting。
- Dependency waiting。
- Queue waiting。
- Artifact creation。
- Retry。
- Failure。
- Cancellation。
- Token usage。

Export machine-readable JSONL or equivalent structured events.

Use monotonic clocks for within-process duration measurement.

Record wall-clock timestamps and process identifiers for cross-restart reconstruction.

Implement a lightweight analysis utility to reconstruct:

- Actual execution dependency relationships。
- Parent-child delegation relationships。
- Concurrent execution intervals。
- Observed critical path。
- Queue and rate-limit bottlenecks。
- Coordination overhead。
- Resource utilization。

Distinguish an observed critical path from a theoretically optimal schedule.

Avoid double-counting nested timing intervals.

Never log API keys or unnecessary sensitive context.

---

## 18. V1/V2 Feature Flags

Provide explicit, reproducible runtime profiles.

Suggested profiles:

    single_sequential
    single_parallel_tools
    multi_sequential
    lsr_v1
    lsr_v2

Definitions:

single_sequential:

- One execution session.
- No child delegation.
- Sequential tool execution.

single_parallel_tools:

- One execution session.
- Parallel safe tool calls.

multi_sequential:

- Multiple isolated sessions.
- At most one active reasoning execution at a time.
- Safe tool parallelism may remain enabled.
- Waiting must still release execution capacity.

lsr_v1:

- Preserve historical or reconstructed V1 behavior.
- Basic multi-session concurrency.
- Existing wait and tool capabilities.

lsr_v2:

- Optimized multi-session execution.
- Batch spawn.
- Dependency-aware dispatch.
- Work-conserving scheduling.
- Parallelism Skill.
- Rate-limit-aware gateway.
- Direct authorized coordination.
- Enhanced performance tracing.

Support independent feature flags, including:

    batch_spawn
    eager_dispatch
    dependency_dispatch
    parallel_tool_calls
    parallel_sessions
    rate_limit_aware
    parallelism_skill
    direct_session_collaboration
    priority_scheduling

Feature flags must actually change runtime behavior or tool availability.

Do not implement cosmetic flags.

Hard safety constraints cannot be disabled merely to create a faster benchmark configuration.

Shared correctness fixes may be applied to every profile and must be documented.

Keep the same model, baseline instructions, task tools and aggregate resource limits when comparing profiles unless explicitly testing those variables.

---

## 19. Runtime Integration API

Provide a stable headless API suitable for external Benchmark Adapters.

It must support:

- Initializing Runtime with a given profile。
- Creating a fresh Agent and workspace。
- Submitting a task instruction。
- Attaching authorized input resources。
- Waiting for the root execution outcome。
- Inspecting relevant child execution states。
- Cancelling an entire task scope。
- Exporting final artifacts。
- Exporting traces and usage。
- Closing Runtime safely。

Provide a machine-readable non-interactive CLI.

Conceptual usage:

    python -m lsr run \
      --profile lsr_v2 \
      --task-file instruction.txt \
      --workspace ./workspace \
      --output ./result.json \
      --trace ./trace.jsonl

Final CLI arguments should match actual implementation.

A benchmark runner must not depend on parsing colored interactive terminal output.

A task must not be reported as fully finished while required child work remains pending.

---

## 20. Tests

Implement real automated tests.

Tests must run without a real API key using Mock Provider.

### Functional Tests

- Session lifecycle。
- Session discovery。
- Run lifecycle。
- Single Writer。
- Tool calling。
- Artifact access。
- Memory access。
- Skill loading。
- Context isolation。
- Context budget。
- Permission enforcement。

### Parallelism Tests

- Multiple independent Session Runs overlap。
- Batch spawn produces multiple independent Runs。
- Ready children start before parent completes further reasoning。
- Safe tools execute concurrently。
- Conflicting write tools do not overlap incorrectly。
- Waiting parents release Worker capacity。
- Waiting does not consume Tool execution permits。
- Wait-any returns completed Run information。
- Dependency-ready Runs start without an additional parent LLM call。
- Dependency failures propagate correctly。
- Circular dependencies are rejected。

### Critical Deadlock Test

Set max_concurrent_runs = 3.

Start three Parent Runs.

Each Parent creates a Child Run and then waits.

Verify:

- All Parent Runs release execution permits。
- Child Runs execute。
- Parent Runs resume。
- The whole workload completes。
- No deadlock occurs。

Repeat using a concurrency capacity of one.

### Resource Tests

- RPM enforcement。
- TPM reservation and reconciliation。
- Concurrency limits。
- Queue limits。
- Fairness。
- Budget reservation races。
- Recursive delegation limits。
- Cancellation while waiting。
- Cancellation during tool execution。

### Recovery Tests

- Restart while waiting。
- Restart with dependency-blocked Runs。
- Restart after batch creation。
- Restart after persisted tool completion。
- Restart after partial tool batch completion。
- No repeated non-idempotent actions。
- Correct budget reconciliation。

### Security Tests

- Cross-agent access。
- Unauthorized session access。
- Child privilege escalation。
- Artifact access control。
- Memory namespace isolation。
- Workspace path traversal。
- Symlink escape。
- Secret leakage。
- Invalid resource configuration。

Use synchronization barriers and deterministic test doubles where possible.

Do not rely exclusively on fragile wall-clock sleep assertions.

---

## 21. Internal Performance Validation

Implement deterministic synthetic scenarios to validate actual runtime mechanics.

These are engineering performance tests, not real-model capability benchmarks.

Required scenarios:

### Scenario A: Independent Runs

Four independent mocked tasks, each requiring the same simulated duration.

Verify overlapping execution under sufficient capacity.

Compare sequential and parallel profiles.

### Scenario B: Uneven Durations

Independent tasks with different durations.

A dependent task should begin as soon as its own dependency succeeds.

Verify that unrelated slow Runs do not introduce a global barrier.

### Scenario C: Batch Spawn

Compare:

- Repeated individual delegation across multiple LLM rounds。
- A single batch delegation。

Record orchestration round trips.

### Scenario D: Nested Delegation

Parent and child Sessions recursively delegate within allowed depth and budget.

Verify correct progress and absence of deadlock.

### Scenario E: Tool Parallelism

Execute multiple safe independent mocked tools.

Verify reduced elapsed time and correct Tool Result correlation.

### Scenario F: Resource Contention

Concurrent tasks attempt access to a shared mutable resource.

Verify safe execution without incorrect final state.

### Scenario G: Rate Limiting

Simulate restricted RPM and TPM.

Verify that increasing Session counts cannot bypass the shared rate limits.

Measure:

- Wall-clock latency。
- Peak concurrent runs。
- Peak concurrent tool calls。
- Queue delay。
- Wait duration。
- LLM round trips。
- Coordination overhead。
- Actual completion state。

Report measured results honestly.

Do not treat Mock Provider results as evidence of real-model accuracy or real-world benchmark speedup.

---

## 22. Project Organization

Use a compact modular structure.

Suggested organization:

    src/lsr/
      agent.py
      models.py
      session.py
      runtime.py
      coordinator.py
      context.py
      config.py
      budget.py
      permissions.py
      events.py
      tracing.py
      profiles.py

      providers/
        base.py
        openai_compatible.py
        mock.py

      rpc/
        session.py
        artifact.py
        memory.py

      tools/
        registry.py
        executor.py
        workspace.py

      storage/
        sqlite.py
        migrations/

      skills/
        loader.py
        builtin/
          session-orchestration/SKILL.md
          parallelism/SKILL.md
          context-management/SKILL.md
          verification/SKILL.md

      channels/
        base.py
        cli.py

    tests/
    examples/
    benchmarks/
      synthetic/

    docs/
      architecture.md
      rpc-specification.md
      concurrency.md
      recovery.md
      profiles.md
      tracing.md
      security.md
      design-decisions.md

Avoid unnecessary Manager, Factory and inheritance layers.

Reuse existing code when correct.

---

## 23. Implementation Priority

Implement in this order:

Phase 1: Repository Assessment and Baseline

- Inspect current implementation。
- Preserve V1 baseline。
- Establish feature profiles。
- Execute existing tests。

Phase 2: Efficient Execution Mechanisms

- Work-conserving scheduler。
- Non-blocking waiting。
- Parallel tool calls。
- Batch spawn。
- Shared rate limiting。

Phase 3: Coordination Optimization

- Declarative dependencies。
- Eager dispatch。
- Direct collaboration。
- Delegation contracts。
- Priority and fairness。

Phase 4: LLM Guidance

- Parallelism Skill。
- Context efficiency。
- Skill discovery and loading。
- Minimal RPC descriptions。

Phase 5: Reliability

- Persistence。
- Recovery。
- Budget enforcement。
- Cancellation。
- Permission checks。

Phase 6: Evaluation Readiness

- Headless execution API。
- Runtime profiles。
- Structured traces。
- Synthetic performance tests。
- Documentation。

Phase 7: Validation

- Run all automated tests。
- Run lint and type checks as configured。
- Run actual mock demonstrations。
- Run synthetic performance scenarios。
- Fix observed defects。
- Repeat necessary tests。

---

## 24. Acceptance Criteria

The implementation is acceptable only if:

- [ ] All sessions use the same Agent Loop.
- [ ] LLM can autonomously decide whether to delegate.
- [ ] Independent sessions execute concurrently.
- [ ] Safe independent tools execute concurrently.
- [ ] Batch spawn is implemented.
- [ ] Ready work starts without unnecessary barriers.
- [ ] Explicit dependencies trigger automatic dispatch.
- [ ] Waiting releases execution resources.
- [ ] Nested delegation does not deadlock.
- [ ] Same-session concurrent state mutation is prevented.
- [ ] Resource budgets are enforced.
- [ ] Provider rate limits are shared.
- [ ] Permission boundaries cannot be bypassed by model instructions.
- [ ] Contexts remain isolated.
- [ ] Artifacts support authorized collaboration.
- [ ] Recovery avoids known duplicate effects.
- [ ] V1/V2 profiles are reproducible.
- [ ] Performance feature flags are functional.
- [ ] Runtime exposes a stable headless API.
- [ ] Structured execution traces are exported.
- [ ] Automated tests actually run.
- [ ] Synthetic performance results are measured.
- [ ] Documentation describes actual implemented behavior.

Do not substitute TODO, NotImplementedError or fake implementations for required features.

---

## 25. Final Deliverables

Deliver:

1. Complete source code.
2. Installation and configuration files.
3. V1-compatible and V2-optimized profiles.
4. Built-in Skills.
5. RPC documentation.
6. Concurrency and recovery implementation.
7. Headless execution API.
8. Automated tests.
9. Synthetic performance tests.
10. Runnable demonstrations.
11. Architecture documentation.
12. Design decision records.
13. Actual validation report.

The final report must describe:

- What was implemented。
- What changed relative to V1。
- What remains unchanged。
- Test counts and actual outcomes。
- Measured synthetic performance。
- Known limitations。
- Security boundaries。
- Any environment blockers。
- Exact commands needed to reproduce results。

Do not claim real-world speedup or quality preservation until an independent real-model evaluation has been completed.

---

## 26. Final Instruction

Begin implementation now.

Build the smallest reliable mechanism capable of executing the widest range of LLM-generated orchestration decisions.

Do not force the LLM into a predetermined cognitive workflow.

Make simple tasks cheap.

Make independent work concurrent.

Make dependent work start as early as safely possible.

Make waiting release resources.

Make state persistent and observable.

Make safety constraints deterministic.

Do not rebuild intelligence inside the harness.

Build a reliable, efficient environment in which intelligence can act.

The ultimate objective of LSR V2 is not maximum concurrency.

It is maximum useful parallelism with preserved task effectiveness.