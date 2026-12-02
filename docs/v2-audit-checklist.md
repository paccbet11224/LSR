# V2 原文逐行核对索引

原文 SHA-256：`157502052fd101018e476bc1eb6e256e18015ccb40a54c766bfa1d297650e027`。共索引 1009 条非空文本行。

本索引保留原行号，要求、字段、示例、建议与 P2 延后项分别标注。章节内条目共享经审阅的实现和测试组引用；行数不等于独立测试数量，文件存在不构成语义正确性的自动证明。实际复现与修复见 [本轮复核报告](v2-audit.md)。

## 第 1 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L5 | 你是一名资深 AI Infrastructure Engineer、Agent Runtime Architect、Concurrent Systems Engineer 和 Python Software Engineer。 | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L7 | 你的任务是实际构建一个完整、可靠、高性能、可测试的 LLM-native Session Runtime V2，简称 LSR V2。 | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L9 | 项目定位： | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L11 | An intent-driven, session-centric, highly concurrent agent runtime with LLM-native orchestration, composable session primitives, isolated execution contexts, and quality-aware parallel execution. | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L13 | 项目的核心目标不是最大化 Session 数量，而是： | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L15 | **Maximum Useful Parallelism under Quality and Resource Constraints.** | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L17 | 在尽可能保持任务执行质量的前提下，降低复杂任务的端到端延迟，减少不必要的 LLM 调用、同步等待、上下文传输和任务协调开销。 | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |
| L19 | 你需要直接在当前项目目录中创建、修改、运行和测试代码，而不是仅仅提供架构建议或伪代码。 | delivery_or_process | docs/architecture.md; docs/v2-audit.md; tests/test_runtime.py |

## 第 2 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L25 | 首先检查： | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L27 | - 当前项目目录。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L28 | - README 与架构文档。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L29 | - 已实现的 Agent、Session、Run 和 Runtime。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L30 | - 已有 Session RPC。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L31 | - 已有 Skills。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L32 | - 已有并发执行机制。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L33 | - 数据库 Schema。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L34 | - Provider 和 Tool Registry。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L35 | - 已有测试及测试结果。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L37 | 如果项目已有 LSR V1： | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L39 | - 保留已有可用功能。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L40 | - 优先进行增量升级。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L41 | - 不无理由重写整个项目。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L42 | - 保存 V1 的可复现基线配置和版本信息。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L43 | - 记录 V1 原本已经具备的能力，不得人为削弱 V1 以夸大 V2 的收益。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L45 | 如果当前目录为空： | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L47 | - 根据本规范实现完整的基础 Runtime。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L48 | - 同时实现 V1-compatible 与 V2-optimized 执行配置。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L49 | - 明确 V1-compatible 是重建基线，不是历史版本。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L51 | 完成检查后自行制定实施计划，然后持续执行，直到完成实际实现和验证。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |
| L53 | 不需要在每一个阶段等待用户确认。 | delivery_or_process | benchmarks/baselines/v1-manifest.json; scripts/check_v2_package.py; reports/v1-baseline-junit.xml |

## 第 3 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L59 | 整个项目必须遵循： | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L61 | Thin Harness + Intelligent LLM + Session Primitives + Skills + Efficient Runtime. | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L65 | LLM 负责所有主要认知决策： | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L67 | - Intent recognition。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L68 | - Semantic session routing。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L69 | - Session reuse。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L70 | - Task decomposition。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L71 | - Dependency discovery。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L72 | - Parallelization strategy。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L73 | - Delegation granularity。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L74 | - Result integration。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L75 | - Semantic verification。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L76 | - Adaptive replanning。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L78 | 不要在 Harness 中重新实现模型本身已经具备的智能。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L82 | Session 是上下文、状态、执行生命周期和资源访问的隔离边界。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L84 | Session 不是 Agent 的核心认知边界。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L86 | 同一个 Agent 可以拥有多个独立 Session，同时共享经过授权的长期记忆、公共约束和执行成果。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L90 | Skills 应描述工作方法、启发式策略和经验。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L92 | Skills 不应成为固定 Workflow。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L94 | 模型可以自主判断是否以及如何使用这些策略。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L98 | RPC 应提供少量、通用、可靠、可组合的系统操作原语。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L100 | LLM 通过 RPC 表达其执行意图。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L102 | Harness 负责可靠执行合法操作。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L106 | Policy 由 LLM 与 Skills 决定。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L108 | Mechanism 由 Runtime 与 Harness 实现。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L110 | LLM 决定： | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L112 | - 是否创建 Session。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L113 | - 创建多少 Session。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L114 | - 如何拆解。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L115 | - 哪些工作可以并行。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L116 | - 哪些结果需要等待。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L117 | - 是否需要验证。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L119 | Harness 决定： | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L121 | - 请求是否有权限。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L122 | - 是否有足够资源。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L123 | - 何时能够实际启动。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L124 | - 如何实现状态一致性。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L125 | - 如何防止死锁。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L126 | - 如何执行取消与恢复。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L127 | - 如何保证预算和资源限制。 | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L129 | 核心原则： | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L131 | Soft rules belong to Skills. | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |
| L133 | Hard constraints belong to Harness. | requirement_or_guidance | src/lsr/app.py; src/lsr/rpc/__init__.py; docs/design-decisions.md; tests/test_runtime.py |

## 第 4 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L139 | 不得为了实现并行而引入以下不必要架构： | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L141 | - 固定 Intent Classification Pipeline。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L142 | - 每次请求都必须经过的 Intent Router LLM。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L143 | - 强制 Task Planner。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L144 | - 固定 Plan-Execute-Reflect Pipeline。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L145 | - 强制性任务拆解。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L146 | - 强制性的多 Agent Review。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L147 | - 固定角色拓扑。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L148 | - 复杂的 Multi-agent Role Framework。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L149 | - 全量预生成 Task DAG。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L150 | - 每种 Session 使用不同的 Agent Loop。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L151 | - 为所有任务预先指定执行步骤。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L152 | - 每轮执行都必须总结 Memory。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L153 | - 默认将全部 Session 历史注入 Context。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L154 | - 不必要的微服务。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L155 | - 为简单调度引入完整分布式 Workflow Engine。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L156 | - 将 LangGraph、LangChain、AutoGen 或 CrewAI 作为核心 Runtime 的必要依赖。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L158 | 允许实现轻量级依赖图、等待图和确定性调度算法。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |
| L160 | 这些属于执行机制，不属于固定认知 Workflow。 | requirement_or_guidance | pyproject.toml; src/lsr/app.py; src/lsr/profiles.py; tests/test_runtime.py |

## 第 5 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L166 | User / Channels | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L168 | v | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L169 | Agent Identity / Policy / Memory | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L171 | v | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L172 | Main Session / LLM | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L174 | +-- Orchestration Skill | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L175 | +-- Parallelism Skill | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L176 | +-- Context Management Skill | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L177 | +-- Verification Skill | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L179 | v | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L180 | Composable Session RPC | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L182 | +-- list / inspect | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L183 | +-- spawn / spawn_batch | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L184 | +-- send | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L185 | +-- wait | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L186 | +-- cancel / suspend / resume | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L187 | +-- artifact / memory | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L189 | v | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L190 | Asynchronous Execution Coordinator | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L192 | +-- Ready Queue | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L193 | +-- Dependency Wakeup | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L194 | +-- Non-blocking Wait | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L195 | +-- Rate Limit Control | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L196 | +-- Priority / Fairness | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L197 | +-- Budget Accounting | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L201 | Session A    Session B  Session C | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L202 | Local State  Local State | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L203 | Context      Context | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L204 | Agent Loop   Agent Loop | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L206 | Parallel     Parallel | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L207 | Tool Calls   Tool Calls | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L209 | v | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L210 | Shared Infrastructure | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L211 | Memory / Artifacts / Events / Persistence | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L212 | LLM Gateway / Tools / Workspace / Sandbox | code_or_field | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L214 | 整个系统只允许存在一套通用 Agent Loop。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L216 | Main Session、Root Session、Child Session 和临时 Control Session 使用相同执行引擎。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |
| L218 | 区别仅来自目标、上下文、权限、Skills 和预算。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; src/lsr/context.py; tests/test_runtime.py; tests/test_concurrency.py |

## 第 6 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L224 | 保留以下最小核心抽象。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L228 | 长期存在的逻辑管理主体。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L230 | 包含： | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L232 | - Identity。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L233 | - Instructions。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L234 | - Default Model。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L235 | - Default Skills。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L236 | - Policies。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L237 | - Memory Namespace。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L238 | - Channels。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L239 | - Session References。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L240 | - Resource Configuration。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L244 | 持久化、可恢复的独立执行空间。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L246 | 包含： | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L248 | - Session ID。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L249 | - Agent ID。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L250 | - Parent Session ID。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L251 | - Objective。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L252 | - Summary。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L253 | - Session Instructions。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L254 | - History References。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L255 | - Workspace Namespace。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L256 | - Enabled Skills。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L257 | - Tool Permissions。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L258 | - Resource Budget。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L259 | - Lifecycle State。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L261 | Session 不等于一次 LLM 请求，也不等于永久运行的进程。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L265 | Session 的一次具体执行实例。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L267 | 包含： | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L269 | - Run ID。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L270 | - Session ID。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L271 | - Input。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L272 | - Status。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L273 | - Deadline。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L274 | - Usage。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L275 | - Dependencies。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L276 | - Checkpoint。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L277 | - Pending Tool Calls。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L278 | - Result。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L279 | - Artifact References。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L281 | 同一个 Session 可以拥有多个顺序执行的 Run。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L285 | 一次 LLM 推理的实际输入。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L287 | Context 应动态构建，包含必要的： | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L289 | - Agent Instructions。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L290 | - Session Objective。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L291 | - Current Input。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L292 | - Relevant History。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L293 | - Selected Memory。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L294 | - Loaded Skills。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L295 | - Dependency Results。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L296 | - Tool Definitions。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L298 | Context 不是 Session 全量历史。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L302 | 可供其他 Session 使用的结构化执行成果。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L304 | 应支持： | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L306 | - 不可变版本。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L307 | - Content Hash。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L308 | - Producer Run。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L309 | - Producer Session。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L310 | - Provenance。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L311 | - Metadata。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L312 | - Access Control。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L316 | 实际执行 Agent Loop 的引擎。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L318 | 不负责预先规定认知流程。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L322 | MVP 不要求独立 Task 类、Task Planner 或完整 Workflow 对象。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |
| L324 | Run、Delegation Contract 与显式依赖关系应足以表达当前需求。 | requirement_or_guidance | src/lsr/models.py; src/lsr/storage/migrations/001_initial.sql; tests/test_runtime.py; tests/test_tools_security_context.py |

## 第 7 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L330 | LSR V2 必须支持三个相互独立的并行层级。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L334 | 多个独立用户请求可以同时执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L336 | 一个长时间运行的任务不得阻塞新的用户交互。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L340 | LLM 可以将相对独立的复杂推理任务分配给多个 Session 并发执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L342 | 例如： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L344 | - 并行研究多个技术方案。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L345 | - 并行分析多个独立代码模块。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L346 | - 并行验证不同结论。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L347 | - 并行处理不同文档。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L351 | 同一轮 LLM Response 中，相互独立且允许并发的 Tool Calls 应能够并行执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L353 | 例如： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L355 | - 同时读取多个文件。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L356 | - 同时执行多个只读查询。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L357 | - 同时读取多个 Artifact。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L358 | - 同时获取多个独立数据源。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |
| L360 | 简单 I/O 操作应优先使用 Tool-level Parallelism，而不是创建额外 Session。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/tools/registry.py; src/lsr/app.py; tests/test_concurrency.py; tests/test_v2.py |

## 第 8 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L366 | 以下功能必须完整实现并通过测试。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L370 | 实现： | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L372 | - session.spawn | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L373 | - session.spawn_batch | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L375 | spawn_batch 应允许在一次 LLM Tool Call 中创建多个独立 Session。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L377 | 每个请求项支持： | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L379 | client_ref | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L380 | title | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L381 | objective | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L382 | context | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L383 | constraints | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L384 | expected_output | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L385 | artifact_refs | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L386 | requested_tools | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L387 | skills | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L388 | budget | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L389 | depends_on | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L391 | 示例： | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L393 | session.spawn_batch([ | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L395 | "client_ref": "research_a", | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L396 | "objective": "Research architecture A" | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L399 | "client_ref": "research_b", | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L400 | "objective": "Research architecture B" | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L403 | "client_ref": "research_c", | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L404 | "objective": "Research architecture C" | code_or_field | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L408 | 返回： | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L410 | - Batch ID。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L411 | - 每个 client_ref 对应的 Session ID。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L412 | - 每个 Run ID。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L413 | - Effective Budget。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L414 | - Effective Permissions。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L415 | - Initial Status。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L417 | 要求： | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L419 | - 非阻塞返回。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L420 | - 不等待 Child Run 完成。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L421 | - 在一个事务内完成必要的权限检查、预算预留及创建。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L422 | - 默认采用明确的 all-or-nothing admission 语义。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L423 | - 支持幂等性。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L424 | - 相同 Idempotency Key 与不同请求内容应报冲突。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L425 | - 创建完成并持久化后立即通知调度器。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L426 | - 不因等待下一轮父 Session 推理而推迟 Child Run 启动。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L428 | 允许同一轮模型响应中的多个 session.spawn 调用获得类似并行收益。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L430 | 不要为了使用 spawn_batch 而强制模型批量拆解所有任务。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/rpc/schemas.py; src/lsr/budget.py; tests/test_v2.py; tests/test_v2_flags.py |
| L434 | 实现轻量级异步 Execution Coordinator。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L436 | 基本原则： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L438 | 只要存在合法的 Ready Run、资源许可且不存在阻塞条件，调度器就不应该无故闲置资源。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L440 | 至少支持： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L442 | - Ready Queue。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L443 | - Run Admission。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L444 | - Dependency Conditions。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L445 | - Run Dispatch。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L446 | - Event-driven Wakeup。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L447 | - Cancellation。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L448 | - Timeout。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L449 | - Resource Limits。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L450 | - Fairness。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L452 | 不得使用一个 Semaphore 覆盖整个 Session 生命周期。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L454 | 分别控制： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L456 | - max_concurrent_runs。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L457 | - max_concurrent_llm_calls。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L458 | - max_concurrent_tool_calls。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L459 | - max_active_sessions。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L460 | - max_queued_runs。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L461 | - max_session_depth。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L463 | 应明确区分： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L465 | - Session 存在。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L466 | - Run 排队。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L467 | - Run 正在执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L468 | - Run 等待子任务。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L469 | - LLM API 请求正在进行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L470 | - Tool 正在执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L472 | 调度器不负责理解任务语义。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/config.py; tests/test_concurrency.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L476 | 实现： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L478 | session.wait( | code_or_field | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L479 | run_ids, | code_or_field | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L480 | mode="all" \| "any", | code_or_field | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L481 | timeout_seconds | code_or_field | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L484 | 要求： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L486 | - 使用 Run ID，避免 Session 多次执行产生歧义。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L487 | - 等待中的 Run 释放执行 Worker 许可。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L488 | - 不持有 LLM API 并发许可。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L489 | - 不持有通用 Tool Execution 许可。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L490 | - 不持有数据库事务。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L491 | - 不通过高频轮询实现。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L492 | - 通过完成事件和持久化状态进行唤醒。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L493 | - 支持超时与取消。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L494 | - 支持部分完成结果。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L495 | - 持久化等待条件。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L496 | - 支持 Runtime 重启后的恢复。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L498 | 在 Agent Loop 中，wait 应能够形成可持久化的 suspension boundary。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L500 | 不要简单地在持有 Worker Semaphore 的协程内部 await 子 Session。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L502 | 对于同时包含 wait 与其他 Tool Calls 的模型响应，必须明确定义工具批次的完成和恢复语义，不得丢失 Tool Result 或重复执行已经完成的调用。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L504 | 必须检测： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L506 | - 自等待。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L507 | - 循环等待。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L508 | - 祖先与后代之间的死锁。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L509 | - 等待同一个 Session 中被 Single Writer 阻塞的后续 Run。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L511 | 等待图与显式依赖图应共同参与必要的循环检测。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/app.py; src/lsr/dependencies.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L515 | 同一轮模型输出中的 Tool Calls，根据工具属性进行安全并行。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L517 | 工具必须声明： | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L519 | - side_effect_class。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L520 | - concurrency_safe。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L521 | - resource_access。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L522 | - timeout。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L523 | - permissions。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L525 | 至少区分： | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L527 | READ_ONLY | code_or_field | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L528 | IDEMPOTENT_WRITE | code_or_field | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L529 | NON_IDEMPOTENT_WRITE | code_or_field | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L531 | 并行执行策略： | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L533 | - 无冲突的只读操作可以并行。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L534 | - 明确操作不同资源的安全写操作可以并行。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L535 | - 同一可变资源上的冲突操作必须进行协调。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L536 | - 未知资源访问范围的写操作默认保守执行。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L537 | - 不得简单地对全部 Tool Calls 使用 asyncio.gather。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L539 | Tool Results 应保持 Provider 协议需要的稳定顺序，并正确关联 Tool Call ID。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L541 | 对于并行 Tool Calls： | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L543 | - 一个普通工具错误不应自动取消全部无关工具。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L544 | - 必须支持单工具超时。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L545 | - 必须记录独立的耗时。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L546 | - 必须正确传播用户取消。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L548 | Session 管理类 RPC 不应因为普通 I/O Tool 的并发容量耗尽而永久无法执行。 | requirement_or_guidance | src/lsr/tools/registry.py; src/lsr/app.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L552 | 实现统一 LLM Gateway。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L554 | 至少支持： | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L556 | - Provider-level concurrency limits。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L557 | - RPM limits。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L558 | - TPM limits。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L559 | - Request timeout。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L560 | - Bounded retries。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L561 | - Exponential backoff。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L562 | - Jitter。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L563 | - Retry-After（Provider 支持时）。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L564 | - Provider usage accounting。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L565 | - Queue duration tracking。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L567 | 限流应尽可能在发送请求前完成，而不是依赖大量 429 错误进行被动控制。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L569 | 合理估算输入 Token，并预留输出 Token。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L571 | 调用后使用真实 Provider Usage 结算。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L573 | 区分： | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L575 | - Estimated Tokens。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L576 | - Reserved Tokens。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L577 | - Actual Tokens。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L578 | - Cached Tokens（Provider 提供时）。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L580 | 速率限制与资源预算必须在所有 Child Sessions 之间统一管理。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L582 | 禁止每个 Session 单独认为自己拥有全部 Provider 配额。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L584 | MVP 支持配置式静态限流，不需要复杂的自适应吞吐控制算法。 | requirement_or_guidance | src/lsr/providers/gateway.py; src/lsr/providers/openai_compatible.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L588 | 长任务不能阻塞整个 Channel。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L590 | 当 Main Session 正在等待或执行时： | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L592 | - 持久化新用户输入。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L593 | - 保持用户请求的 correlation ID。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L594 | - 允许统一 Runtime 中的轻量 Control Run 或 Control Session 处理新输入。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L595 | - 让 LLM 自主判断新输入是独立任务、补充需求、状态查询还是取消操作。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L596 | - 通过 RPC 转发到正确的 Session。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L597 | - 遵守 Single Writer per Session。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L599 | 不得为即时响应而让多个 Run 无控制地修改同一 Session 历史。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L601 | 用户可见回复必须正确对应原始请求。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_runtime.py; tests/test_v2.py |
| L605 | 实现内置 Parallelism Skill。 | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/context.py; tests/test_v2_flags.py |
| L607 | 详细内容见后续章节。 | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/context.py; tests/test_v2_flags.py |

## 第 9 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L613 | 以下能力也是 V2 交付范围，但应在 P0 稳定后实现。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L617 | 扩展 session.spawn 和 session.spawn_batch。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L619 | 支持： | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L621 | depends_on: list[RunRef] | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L623 | 示例： | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L625 | session.spawn( | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L626 | objective="Implement API according to database schema", | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L627 | depends_on=[database_run_id] | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L630 | 语义： | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L632 | - 默认在所有依赖 Run 成功后自动进入 Ready Queue。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L633 | - 不需要父 Session 再调用 LLM 检查状态。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L634 | - 下游 Session 可以读取经授权的依赖 Artifact。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L635 | - 依赖失败时不得静默启动。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L636 | - 记录 DependencyFailed 等明确状态或错误。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L637 | - 允许调用者显式选择是否接受部分失败结果。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L638 | - 防止循环依赖。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L639 | - 支持持久化与恢复。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L641 | spawn_batch 支持通过 client_ref 声明同批任务之间的依赖。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L643 | 例如： | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L645 | A: database design | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L646 | B: API implementation, depends_on A | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L647 | C: security review | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L648 | D: integration tests, depends_on B and C | code_or_field | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L650 | 依赖关系由 LLM 声明。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L652 | Harness 只负责验证与执行，不负责自动推断全部任务依赖。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L654 | 该机制不等于完整 Workflow Engine。 | requirement_or_guidance | src/lsr/dependencies.py; src/lsr/rpc/__init__.py; src/lsr/storage/migrations/003_v2.sql; tests/test_v2.py |
| L658 | 合法且已经 Ready 的任务应尽早开始执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L660 | 不要等待父 Session： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L662 | - 完成全部规划。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L663 | - 创建所有潜在子任务。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L664 | - 进入下一轮 LLM 推理。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L665 | - 主动轮询子任务状态。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L667 | 对于同一批创建请求，在事务成功提交后立即调度已就绪 Run。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L669 | MVP 不要求在模型尚未完成整个 Tool Call 参数输出时执行。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L671 | 不得执行未完整接收、未校验的 Streaming Tool Arguments。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/rpc/__init__.py; tests/test_v2_flags.py; tests/test_v2.py |
| L675 | 支持根据真实依赖等待必要结果。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L677 | 如果 Task D 只依赖 Task A，就不应该等待 B、C 完成。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L679 | 应通过： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L681 | - depends_on。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L682 | - wait(all)。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L683 | - wait(any)。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L684 | - Artifact References。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L686 | 实现细粒度协调。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L688 | 不要将所有 Child Sessions 强制放在同一个 Barrier 后面。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/dependencies.py; tests/test_concurrency.py; reports/v2-audit-synthetic.json |
| L692 | 允许 Child Session 在明确权限范围内直接： | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L694 | - 向其他 Session 发送消息。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L695 | - 创建后续 Child Session。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L696 | - 等待依赖 Run。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L697 | - 读取相关 Artifact。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L698 | - 保存执行成果。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L700 | 不要求所有通信通过 Main Session 中转。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L702 | Session 之间的访问权限必须由程序检查。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L704 | 直接协作不得成为权限提升或预算逃逸的途径。 | requirement_or_guidance | src/lsr/rpc/__init__.py; src/lsr/budget.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L708 | 提供轻量结构化委派信息。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L710 | 建议字段： | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L712 | objective | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L713 | global_objective | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L714 | constraints | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L715 | expected_output | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L716 | acceptance_criteria | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L717 | input_artifacts | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L718 | depends_on | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L719 | priority_hint | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L720 | budget | code_or_field | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L722 | 除核心 objective 外，其他字段根据任务需要选择。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L724 | 不要强制 LLM 为简单任务填写大量无意义字段。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L726 | 优先保证： | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L728 | - 必要公共约束得到保留。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L729 | - 子任务目标明确。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L730 | - 成果能够被下游消费。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L731 | - 重要结果可验证。 | requirement_or_guidance | src/lsr/rpc/schemas.py; src/lsr/rpc/__init__.py; src/lsr/context.py; tests/test_v2.py; tests/test_tools_security_context.py |
| L735 | 支持少量明确的调度优先级，例如： | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L737 | - Interactive。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L738 | - Normal。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L739 | - Background。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L741 | LLM 可以提供 priority_hint，但不能自行突破系统限制。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L743 | 应实现基本 Aging 或其他简洁的防饥饿策略。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L745 | 避免某个拥有大量 Child Sessions 的任务长期独占全部执行资源。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L747 | 对显式依赖链中的解阻塞任务，可以进行有限优先级提升。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L749 | 不要假设 LLM 提供的耗时估计一定准确。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |
| L751 | 不需要实现复杂的全局最优调度器。 | requirement_or_guidance | src/lsr/coordinator.py; src/lsr/models.py; tests/test_v2.py; tests/test_v2_flags.py; tests/test_v2_audit.py |

## 第 10 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L757 | 以下能力不是本次交付的强制功能： | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L759 | - Adaptive Model Selection。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L760 | - Streaming Tool Dispatch。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L761 | - Adaptive Concurrency。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L762 | - Speculative Execution。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L763 | - Distributed Workers。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L764 | - Automatic Learned Scheduling Policy。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L765 | - Cross-provider Dynamic Model Routing。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L766 | - Predictive Critical Path Scheduling。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L768 | 如果实现其中任何功能，必须： | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L770 | - 具有独立 Feature Flag。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L771 | - 不破坏 V1/V2 对照实验。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L772 | - 不改变默认基础模型。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L773 | - 具备实际测试。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L774 | - 记录设计理由。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |
| L776 | 优先交付可靠的 P0/P1，而不是增加大量未经验证的高级机制。 | deferred_optional | src/lsr/profiles.py; pyproject.toml; docs/v2-audit.md |

## 第 11 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L782 | 创建实际文件： | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L784 | skills/parallelism/SKILL.md | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L786 | 应包含合法的 Skill Metadata，并完整表达以下指导内容。 | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L790 | You are an autonomous agent with access to isolated execution sessions and concurrent tools. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L792 | Your goal is to complete user tasks efficiently without sacrificing correctness. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L794 | Maximize useful parallelism, not the number of sessions. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L798 | - Solve simple tasks directly. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L799 | - Prefer parallel tool calls for independent lightweight I/O. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L800 | - Use multiple sessions for independent reasoning-heavy or context-intensive work. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L801 | - Keep tightly coupled reasoning in the same session when delegation would lose important information. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L802 | - Avoid unnecessary planning rounds. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L803 | - Avoid decomposing tasks merely because parallel execution is available. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L807 | - Identify independent work as early as practical. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L808 | - Spawn independent sessions together when possible. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L809 | - Prefer batch spawning when several tasks are already known. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L810 | - Start useful work before planning every remaining step. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L811 | - Continue useful local work instead of waiting prematurely. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L815 | - Distinguish genuine dependencies from convenient ordering. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L816 | - Do not impose artificial barriers. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L817 | - Declare dependencies when downstream work is already known. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L818 | - Wait only for the results required by the next action. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L819 | - Prefer event-driven coordination over repeated status inspection. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L820 | - Use wait-any when partial completion can enable useful work. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L821 | - Do not create circular dependencies. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L825 | - Delegate substantial, independently useful work. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L826 | - Avoid one session per trivial operation. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L827 | - Avoid copying entire conversation histories. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L828 | - Avoid excessive recursive delegation. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L829 | - Consider coordination and aggregation overhead. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L830 | - Group tightly related subtasks when beneficial. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L834 | - Preserve the user's global objective. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L835 | - Pass essential constraints to delegated sessions. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L836 | - Establish shared interfaces before independently implementing coupled modules. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L837 | - Use versioned artifacts when exchanging structured outputs. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L838 | - Avoid conflicting concurrent writes. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L842 | - Choose parallel execution only when the expected benefit justifies the coordination risk. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L843 | - Preserve critical information during delegation. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L844 | - Validate important outputs using available deterministic checks. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L845 | - Resolve contradictory results before final integration. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L846 | - Retry only affected work when possible. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L847 | - Do not claim task completion if required dependencies have failed. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L851 | Parallel where beneficial. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L853 | Sequential where necessary. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L855 | Verify where consequential. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |
| L857 | This skill is guidance, not a mandatory execution workflow. | requirement_or_guidance | skills/parallelism/SKILL.md; src/lsr/skills/builtin/parallelism/SKILL.md; tests/test_v2_flags.py |

## 第 12 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L863 | Context Builder must: | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L865 | - Dynamically assemble inference input. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L866 | - Preserve current instructions and objectives. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L867 | - Preserve important constraints. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L868 | - Preserve complete Tool Call / Tool Result groups. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L869 | - Include only relevant history. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L870 | - Load Skills progressively. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L871 | - Retrieve Memory on demand. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L872 | - Retrieve Artifact content on demand. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L873 | - Enforce context budget. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L874 | - Preserve original persisted history. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L876 | Child Sessions must not automatically inherit all Parent Messages. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L878 | Prefer: | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L880 | - Compact task instructions. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L881 | - Essential global constraints. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L882 | - Relevant memory. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L883 | - Artifact references. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L884 | - Explicit dependency results. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L886 | Do not add mandatory summarization LLM calls to every execution step. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L888 | When Provider supports prompt caching: | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L890 | - Keep stable prompt prefixes where practical. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L891 | - Record cached-token information when available. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |
| L892 | - Do not claim cache effectiveness without measured evidence. | requirement_or_guidance | src/lsr/context.py; src/lsr/skills/__init__.py; tests/test_tools_security_context.py; tests/test_spec_audit.py |

## 第 13 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L898 | Session-level context isolation does not imply OS-level sandbox isolation. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L900 | Implement: | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L902 | - Per-session logical workspace namespaces. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L903 | - Explicit shared workspace grants. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L904 | - Artifact access control. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L905 | - Resource conflict management. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L906 | - Path traversal protection. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L907 | - Symlink escape protection. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L908 | - File size limits. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L910 | For coding tasks: | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L912 | - Use separate workspaces or Git Worktrees where appropriate. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L913 | - Allow explicitly authorized shared workspaces. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L914 | - Coordinate conflicting writes. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L915 | - Preserve common interfaces. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L916 | - Validate integrated results. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L918 | Unknown resource access patterns must be handled conservatively. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L920 | The same mutable file or repository must not be modified concurrently without an explicit safe coordination strategy. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L922 | Terminal access is disabled by default outside a trusted sandbox. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |
| L924 | Do not describe an ordinary local directory or subprocess as a security sandbox. | requirement_or_guidance | src/lsr/tools/workspace.py; src/lsr/tools/registry.py; src/lsr/headless.py; tests/test_tools_security_context.py; tests/test_v2.py; tests/test_v2_audit.py |

## 第 14 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L930 | Retain or implement a persistent State Store. | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L932 | Default stack: | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L934 | - Python 3.12+。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L935 | - asyncio。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L936 | - SQLite。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L937 | - Typed configuration。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L938 | - OpenAI-compatible Provider。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L939 | - Mock Provider。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L940 | - pytest / pytest-asyncio。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L942 | If existing project has an equivalent reliable implementation, do not rewrite it merely to match these defaults. | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L944 | Session Status: | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L946 | ACTIVE | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L947 | SUSPENDED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L948 | ARCHIVED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L950 | Run Status: | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L952 | QUEUED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L953 | RUNNING | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L954 | WAITING | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L955 | SUSPENDED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L956 | SUCCEEDED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L957 | FAILED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L958 | CANCELLED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L959 | INTERRUPTED | code_or_field | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L961 | Represent dependency-blocked Runs explicitly, either through a separate status or persisted readiness metadata. | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L963 | Requirements: | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L965 | - Validated state transitions。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L966 | - Single Writer per Session。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L967 | - Atomic budget reservation。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L968 | - Durable Run creation。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L969 | - Durable Tool Call records。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L970 | - Durable Wait Conditions。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L971 | - Durable Dependency Conditions。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L972 | - Checkpoint。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L973 | - Event-driven recovery。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L974 | - Transactionally consistent critical state changes。 | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L976 | Never hold a database transaction while waiting for network or LLM responses. | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L978 | The initial implementation targets a single Runtime process. | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |
| L980 | Do not claim distributed execution guarantees without implementing distributed coordination. | requirement_or_guidance | src/lsr/storage/__init__.py; src/lsr/models.py; src/lsr/app.py; tests/test_recovery_provider.py; tests/test_v2_audit.py |

## 第 15 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L986 | All limits must be enforced by code. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L988 | Required limits: | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L990 | - Maximum active sessions。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L991 | - Maximum queued runs。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L992 | - Maximum concurrent runs。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L993 | - Maximum LLM requests。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L994 | - Maximum concurrent tools。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L995 | - Maximum delegation depth。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L996 | - Maximum child sessions。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L997 | - Maximum steps。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L998 | - Maximum tool calls。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L999 | - Token budget。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1000 | - Execution deadline。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1002 | Child Sessions inherit only authorized capabilities. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1004 | Aggregate reservations must prevent concurrent children from independently consuming the same remaining budget. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1006 | Budget must include delegated work, not merely the Parent Session's own Token Usage. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1008 | RPC caller identity must be injected by Runtime. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1010 | Never trust caller identity fields generated by the model. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1012 | Side-effectful tool operations require: | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1014 | - Explicit classification。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1015 | - Persistent invocation records。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1016 | - Idempotency where supported。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1017 | - Safe retry behavior。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1018 | - Clear uncertain-outcome handling。 | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1020 | Do not automatically replay an external non-idempotent action whose previous result is unknown. | requirement_or_guidance | src/lsr/budget.py; src/lsr/rpc/__init__.py; src/lsr/config.py; tests/test_tools_security_context.py; tests/test_v2_audit.py; tests/test_v2.py |

## 第 16 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1026 | Implement recovery for: | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1028 | - Queued Runs。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1029 | - Interrupted Runs。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1030 | - Waiting Runs。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1031 | - Dependency-blocked Runs。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1032 | - Persisted tool batches。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1033 | - Child Session creation。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1034 | - Budget reservations。 | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1036 | Recovery requirements: | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1038 | - Do not recreate successfully persisted children. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1039 | - Do not repeat completed Tool Calls. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1040 | - Restore pending dependencies. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1041 | - Restore waiting conditions. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1042 | - Reconcile reservations. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1043 | - Detect uncertain external side effects. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1044 | - Resume only when safe. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1045 | - Record recovery events. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1047 | Cancellation must: | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1049 | - Stop new work admission for the target Run. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1050 | - Cancel active operations where possible. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1051 | - Release resources. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1052 | - Notify affected waiters and dependent Runs. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1053 | - Preserve relevant history and artifacts. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1055 | Support explicit cascade cancellation. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |
| L1057 | Do not imply that cancellation automatically reverses external actions. | requirement_or_guidance | src/lsr/app.py; src/lsr/coordinator.py; tests/test_recovery_provider.py; tests/test_v2_audit.py; tests/test_v2.py |

## 第 17 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1063 | V2 must expose enough evidence to explain actual performance. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1065 | Every relevant operation must be traceable by: | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1067 | - Agent ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1068 | - Session ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1069 | - Run ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1070 | - Parent Run ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1071 | - Correlation ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1072 | - Tool Call ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1073 | - Dependency ID。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1074 | - Timestamp。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1075 | - Duration。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1077 | Track: | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1079 | - Request arrival。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1080 | - First LLM request。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1081 | - Session creation。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1082 | - Run queued。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1083 | - Run ready。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1084 | - Run started。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1085 | - Run waiting。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1086 | - Run resumed。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1087 | - Run completed。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1088 | - LLM request start and end。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1089 | - Tool call start and end。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1090 | - Rate-limit waiting。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1091 | - Dependency waiting。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1092 | - Queue waiting。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1093 | - Artifact creation。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1094 | - Retry。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1095 | - Failure。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1096 | - Cancellation。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1097 | - Token usage。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1099 | Export machine-readable JSONL or equivalent structured events. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1101 | Use monotonic clocks for within-process duration measurement. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1103 | Record wall-clock timestamps and process identifiers for cross-restart reconstruction. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1105 | Implement a lightweight analysis utility to reconstruct: | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1107 | - Actual execution dependency relationships。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1108 | - Parent-child delegation relationships。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1109 | - Concurrent execution intervals。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1110 | - Observed critical path。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1111 | - Queue and rate-limit bottlenecks。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1112 | - Coordination overhead。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1113 | - Resource utilization。 | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1115 | Distinguish an observed critical path from a theoretically optimal schedule. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1117 | Avoid double-counting nested timing intervals. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |
| L1119 | Never log API keys or unnecessary sensitive context. | requirement_or_guidance | src/lsr/events.py; src/lsr/tracing.py; src/lsr/storage/__init__.py; tests/test_v2.py; tests/test_v2_audit.py; reports/v2-audit-synthetic.json |

## 第 18 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1125 | Provide explicit, reproducible runtime profiles. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1127 | Suggested profiles: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1129 | single_sequential | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1130 | single_parallel_tools | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1131 | multi_sequential | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1132 | lsr_v1 | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1133 | lsr_v2 | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1135 | Definitions: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1137 | single_sequential: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1139 | - One execution session. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1140 | - No child delegation. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1141 | - Sequential tool execution. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1143 | single_parallel_tools: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1145 | - One execution session. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1146 | - Parallel safe tool calls. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1148 | multi_sequential: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1150 | - Multiple isolated sessions. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1151 | - At most one active reasoning execution at a time. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1152 | - Safe tool parallelism may remain enabled. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1153 | - Waiting must still release execution capacity. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1155 | lsr_v1: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1157 | - Preserve historical or reconstructed V1 behavior. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1158 | - Basic multi-session concurrency. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1159 | - Existing wait and tool capabilities. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1161 | lsr_v2: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1163 | - Optimized multi-session execution. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1164 | - Batch spawn. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1165 | - Dependency-aware dispatch. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1166 | - Work-conserving scheduling. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1167 | - Parallelism Skill. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1168 | - Rate-limit-aware gateway. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1169 | - Direct authorized coordination. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1170 | - Enhanced performance tracing. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1172 | Support independent feature flags, including: | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1174 | batch_spawn | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1175 | eager_dispatch | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1176 | dependency_dispatch | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1177 | parallel_tool_calls | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1178 | parallel_sessions | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1179 | rate_limit_aware | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1180 | parallelism_skill | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1181 | direct_session_collaboration | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1182 | priority_scheduling | code_or_field | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1184 | Feature flags must actually change runtime behavior or tool availability. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1186 | Do not implement cosmetic flags. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1188 | Hard safety constraints cannot be disabled merely to create a faster benchmark configuration. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1190 | Shared correctness fixes may be applied to every profile and must be documented. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |
| L1192 | Keep the same model, baseline instructions, task tools and aggregate resource limits when comparing profiles unless explicitly testing those variables. | requirement_or_guidance | src/lsr/profiles.py; docs/profiles.md; tests/test_v2_flags.py; tests/test_v2.py |

## 第 19 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1198 | Provide a stable headless API suitable for external Benchmark Adapters. | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1200 | It must support: | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1202 | - Initializing Runtime with a given profile。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1203 | - Creating a fresh Agent and workspace。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1204 | - Submitting a task instruction。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1205 | - Attaching authorized input resources。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1206 | - Waiting for the root execution outcome。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1207 | - Inspecting relevant child execution states。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1208 | - Cancelling an entire task scope。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1209 | - Exporting final artifacts。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1210 | - Exporting traces and usage。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1211 | - Closing Runtime safely。 | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1213 | Provide a machine-readable non-interactive CLI. | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1215 | Conceptual usage: | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1217 | python -m lsr run \ | code_or_field | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1218 | --profile lsr_v2 \ | code_or_field | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1219 | --task-file instruction.txt \ | code_or_field | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1220 | --workspace ./workspace \ | code_or_field | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1221 | --output ./result.json \ | code_or_field | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1222 | --trace ./trace.jsonl | code_or_field | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1224 | Final CLI arguments should match actual implementation. | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1226 | A benchmark runner must not depend on parsing colored interactive terminal output. | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |
| L1228 | A task must not be reported as fully finished while required child work remains pending. | requirement_or_guidance | src/lsr/headless.py; src/lsr/channels/headless.py; tests/test_v2.py; tests/test_v2_audit.py |

## 第 20 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1234 | Implement real automated tests. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1236 | Tests must run without a real API key using Mock Provider. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1240 | - Session lifecycle。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1241 | - Session discovery。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1242 | - Run lifecycle。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1243 | - Single Writer。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1244 | - Tool calling。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1245 | - Artifact access。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1246 | - Memory access。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1247 | - Skill loading。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1248 | - Context isolation。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1249 | - Context budget。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1250 | - Permission enforcement。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1254 | - Multiple independent Session Runs overlap。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1255 | - Batch spawn produces multiple independent Runs。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1256 | - Ready children start before parent completes further reasoning。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1257 | - Safe tools execute concurrently。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1258 | - Conflicting write tools do not overlap incorrectly。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1259 | - Waiting parents release Worker capacity。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1260 | - Waiting does not consume Tool execution permits。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1261 | - Wait-any returns completed Run information。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1262 | - Dependency-ready Runs start without an additional parent LLM call。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1263 | - Dependency failures propagate correctly。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1264 | - Circular dependencies are rejected。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1268 | Set max_concurrent_runs = 3. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1270 | Start three Parent Runs. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1272 | Each Parent creates a Child Run and then waits. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1274 | Verify: | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1276 | - All Parent Runs release execution permits。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1277 | - Child Runs execute。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1278 | - Parent Runs resume。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1279 | - The whole workload completes。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1280 | - No deadlock occurs。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1282 | Repeat using a concurrency capacity of one. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1286 | - RPM enforcement。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1287 | - TPM reservation and reconciliation。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1288 | - Concurrency limits。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1289 | - Queue limits。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1290 | - Fairness。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1291 | - Budget reservation races。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1292 | - Recursive delegation limits。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1293 | - Cancellation while waiting。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1294 | - Cancellation during tool execution。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1298 | - Restart while waiting。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1299 | - Restart with dependency-blocked Runs。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1300 | - Restart after batch creation。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1301 | - Restart after persisted tool completion。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1302 | - Restart after partial tool batch completion。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1303 | - No repeated non-idempotent actions。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1304 | - Correct budget reconciliation。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1308 | - Cross-agent access。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1309 | - Unauthorized session access。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1310 | - Child privilege escalation。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1311 | - Artifact access control。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1312 | - Memory namespace isolation。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1313 | - Workspace path traversal。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1314 | - Symlink escape。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1315 | - Secret leakage。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1316 | - Invalid resource configuration。 | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1318 | Use synchronization barriers and deterministic test doubles where possible. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |
| L1320 | Do not rely exclusively on fragile wall-clock sleep assertions. | requirement_or_guidance | tests; pyproject.toml; reports/v2-audit-final.xml |

## 第 21 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1326 | Implement deterministic synthetic scenarios to validate actual runtime mechanics. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1328 | These are engineering performance tests, not real-model capability benchmarks. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1330 | Required scenarios: | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1334 | Four independent mocked tasks, each requiring the same simulated duration. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1336 | Verify overlapping execution under sufficient capacity. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1338 | Compare sequential and parallel profiles. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1342 | Independent tasks with different durations. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1344 | A dependent task should begin as soon as its own dependency succeeds. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1346 | Verify that unrelated slow Runs do not introduce a global barrier. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1350 | Compare: | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1352 | - Repeated individual delegation across multiple LLM rounds。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1353 | - A single batch delegation。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1355 | Record orchestration round trips. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1359 | Parent and child Sessions recursively delegate within allowed depth and budget. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1361 | Verify correct progress and absence of deadlock. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1365 | Execute multiple safe independent mocked tools. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1367 | Verify reduced elapsed time and correct Tool Result correlation. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1371 | Concurrent tasks attempt access to a shared mutable resource. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1373 | Verify safe execution without incorrect final state. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1377 | Simulate restricted RPM and TPM. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1379 | Verify that increasing Session counts cannot bypass the shared rate limits. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1381 | Measure: | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1383 | - Wall-clock latency。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1384 | - Peak concurrent runs。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1385 | - Peak concurrent tool calls。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1386 | - Queue delay。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1387 | - Wait duration。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1388 | - LLM round trips。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1389 | - Coordination overhead。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1390 | - Actual completion state。 | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1392 | Report measured results honestly. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |
| L1394 | Do not treat Mock Provider results as evidence of real-model accuracy or real-world benchmark speedup. | requirement_or_guidance | benchmarks/synthetic/__main__.py; reports/v2-audit-synthetic.json |

## 第 22 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1400 | Use a compact modular structure. | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1402 | Suggested organization: | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1404 | src/lsr/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1405 | agent.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1406 | models.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1407 | session.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1408 | runtime.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1409 | coordinator.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1410 | context.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1411 | config.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1412 | budget.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1413 | permissions.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1414 | events.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1415 | tracing.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1416 | profiles.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1418 | providers/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1419 | base.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1420 | openai_compatible.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1421 | mock.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1423 | rpc/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1424 | session.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1425 | artifact.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1426 | memory.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1428 | tools/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1429 | registry.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1430 | executor.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1431 | workspace.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1433 | storage/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1434 | sqlite.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1435 | migrations/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1437 | skills/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1438 | loader.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1439 | builtin/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1440 | session-orchestration/SKILL.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1441 | parallelism/SKILL.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1442 | context-management/SKILL.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1443 | verification/SKILL.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1445 | channels/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1446 | base.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1447 | cli.py | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1449 | tests/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1450 | examples/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1451 | benchmarks/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1452 | synthetic/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1454 | docs/ | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1455 | architecture.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1456 | rpc-specification.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1457 | concurrency.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1458 | recovery.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1459 | profiles.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1460 | tracing.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1461 | security.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1462 | design-decisions.md | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1464 | Avoid unnecessary Manager, Factory and inheritance layers. | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |
| L1466 | Reuse existing code when correct. | suggested_layout | src/lsr; docs/architecture.md; docs/v2-audit.md |

## 第 23 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1472 | Implement in this order: | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1474 | Phase 1: Repository Assessment and Baseline | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1476 | - Inspect current implementation。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1477 | - Preserve V1 baseline。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1478 | - Establish feature profiles。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1479 | - Execute existing tests。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1481 | Phase 2: Efficient Execution Mechanisms | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1483 | - Work-conserving scheduler。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1484 | - Non-blocking waiting。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1485 | - Parallel tool calls。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1486 | - Batch spawn。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1487 | - Shared rate limiting。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1489 | Phase 3: Coordination Optimization | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1491 | - Declarative dependencies。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1492 | - Eager dispatch。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1493 | - Direct collaboration。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1494 | - Delegation contracts。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1495 | - Priority and fairness。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1497 | Phase 4: LLM Guidance | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1499 | - Parallelism Skill。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1500 | - Context efficiency。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1501 | - Skill discovery and loading。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1502 | - Minimal RPC descriptions。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1504 | Phase 5: Reliability | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1506 | - Persistence。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1507 | - Recovery。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1508 | - Budget enforcement。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1509 | - Cancellation。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1510 | - Permission checks。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1512 | Phase 6: Evaluation Readiness | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1514 | - Headless execution API。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1515 | - Runtime profiles。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1516 | - Structured traces。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1517 | - Synthetic performance tests。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1518 | - Documentation。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1520 | Phase 7: Validation | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1522 | - Run all automated tests。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1523 | - Run lint and type checks as configured。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1524 | - Run actual mock demonstrations。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1525 | - Run synthetic performance scenarios。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1526 | - Fix observed defects。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1527 | - Repeat necessary tests。 | delivery_or_process | docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |

## 第 24 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1533 | The implementation is acceptable only if: | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1535 | - [ ] All sessions use the same Agent Loop. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1536 | - [ ] LLM can autonomously decide whether to delegate. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1537 | - [ ] Independent sessions execute concurrently. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1538 | - [ ] Safe independent tools execute concurrently. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1539 | - [ ] Batch spawn is implemented. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1540 | - [ ] Ready work starts without unnecessary barriers. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1541 | - [ ] Explicit dependencies trigger automatic dispatch. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1542 | - [ ] Waiting releases execution resources. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1543 | - [ ] Nested delegation does not deadlock. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1544 | - [ ] Same-session concurrent state mutation is prevented. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1545 | - [ ] Resource budgets are enforced. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1546 | - [ ] Provider rate limits are shared. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1547 | - [ ] Permission boundaries cannot be bypassed by model instructions. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1548 | - [ ] Contexts remain isolated. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1549 | - [ ] Artifacts support authorized collaboration. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1550 | - [ ] Recovery avoids known duplicate effects. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1551 | - [ ] V1/V2 profiles are reproducible. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1552 | - [ ] Performance feature flags are functional. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1553 | - [ ] Runtime exposes a stable headless API. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1554 | - [ ] Structured execution traces are exported. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1555 | - [ ] Automated tests actually run. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1556 | - [ ] Synthetic performance results are measured. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1557 | - [ ] Documentation describes actual implemented behavior. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |
| L1559 | Do not substitute TODO, NotImplementedError or fake implementations for required features. | requirement_or_guidance | docs/v2-acceptance.md; docs/v2-audit.md; reports/v2-audit-final.xml; reports/v2-audit-synthetic.json |

## 第 25 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1565 | Deliver: | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1567 | 1. Complete source code. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1568 | 2. Installation and configuration files. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1569 | 3. V1-compatible and V2-optimized profiles. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1570 | 4. Built-in Skills. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1571 | 5. RPC documentation. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1572 | 6. Concurrency and recovery implementation. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1573 | 7. Headless execution API. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1574 | 8. Automated tests. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1575 | 9. Synthetic performance tests. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1576 | 10. Runnable demonstrations. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1577 | 11. Architecture documentation. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1578 | 12. Design decision records. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1579 | 13. Actual validation report. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1581 | The final report must describe: | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1583 | - What was implemented。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1584 | - What changed relative to V1。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1585 | - What remains unchanged。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1586 | - Test counts and actual outcomes。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1587 | - Measured synthetic performance。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1588 | - Known limitations。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1589 | - Security boundaries。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1590 | - Any environment blockers。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1591 | - Exact commands needed to reproduce results。 | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |
| L1593 | Do not claim real-world speedup or quality preservation until an independent real-model evaluation has been completed. | delivery_or_process | README.md; docs/v2-validation.md; docs/v2-audit.md; reports/v2-audit-final.xml |

## 第 26 节

| 原行号 | 原文 | 分类 | 实现 / 验证 |
|---|---|---|---|
| L1599 | Begin implementation now. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1601 | Build the smallest reliable mechanism capable of executing the widest range of LLM-generated orchestration decisions. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1603 | Do not force the LLM into a predetermined cognitive workflow. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1605 | Make simple tasks cheap. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1607 | Make independent work concurrent. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1609 | Make dependent work start as early as safely possible. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1611 | Make waiting release resources. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1613 | Make state persistent and observable. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1615 | Make safety constraints deterministic. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1617 | Do not rebuild intelligence inside the harness. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1619 | Build a reliable, efficient environment in which intelligence can act. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1621 | The ultimate objective of LSR V2 is not maximum concurrency. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
| L1623 | It is maximum useful parallelism with preserved task effectiveness. | delivery_or_process | docs/architecture.md; docs/design-decisions.md; tests/test_runtime.py; reports/v2-audit-final.xml |
