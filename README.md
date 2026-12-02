# LLM-native Session Runtime（LSR）

当前版本 **0.2.1 / LSR V2**，按 [开发 V2 原文](LSR_V2_SPEC.md) 在既有 0.1.2 上增量升级。
新增原子批量创建、声明式依赖、就绪调度、检查点公平让出、资源感知工具并行、共享 RPM/TPM
Gateway、Parallelism Skill、五种运行配置及任务范围 API。实际交付证据见
[V2 验收映射](docs/v2-acceptance.md) 和 [V2 验证报告](docs/v2-validation.md)。
原始代码及 SHA-256 清单保存在 `benchmarks/baselines/`；早期验收文档保留为 V1 历史记录。

第二轮严格复核修复了等待崩溃窗口、混合副作用恢复、取消竞态、限流许可占用、资源约束与导出
Hash 等问题。见 [复现和修复记录](docs/v2-audit.md) 及 [原文逐行索引](docs/v2-audit-checklist.md)。

真实模型配对测试及发现的问题、修复和原始轨迹见 [V1/V2 实测报告](docs/real-v1-v2.md)。
这里的 V1 是当前引擎的兼容 profile，历史 0.1.2 源码仍独立保存；不能混称为历史二进制对比。

新增 [RealMem 项目 Session 持续复用最小方法](benchmarks/realmem/README.md)：在适配器层比较
项目独立工作 Session、共享工作 Session 和每次新建工作 Session。已提供时间边界验证、
持久状态和无费用 Demo；尚无真实模型质量或提速结论。

无交互运行（Mock，无需密钥）：

```powershell
python -m lsr run --profile lsr_v2 --mock --task-file examples/v2-task.txt --workspace .lsr/headless --output reports/task-result.json --trace reports/task-trace.jsonl
python -m benchmarks.synthetic --output reports/v2-synthetic.json --repetitions 3
```

结果 JSON 包含整个委派范围的完成状态、实际 Usage、Artifact 内容和轨迹分析。
Python 接口为 `runtime.task_api.submit/wait/inspect/cancel/artifacts/export`，详见
[Headless API](docs/headless-api.md)、[Profiles](docs/profiles.md)、[Tracing](docs/tracing.md)。

**Thin Harness + Intelligent LLM + Session Primitives + Skills**。

认知决策留给模型，Skill 提供指导，Runtime 保证执行语义。
现有原语的职责与必要性审视见 [LLM-native 设计边界](docs/llm-native-design.md)。

LSR 是 Python 3.12+ 的模块化单体 Agent Runtime。一个持久化 Agent 身份可以拥有多个独立
Session；所有 Session 使用相同的异步 Agent Loop。模型自主选择直接回答、发现已有任务、
创建 Session、发送修正、等待成果或整合 Artifact；程序执行权限、预算、并发与恢复约束。

**本地一键启动：双击项目根目录的 Start.cmd。** 首次在本机填写 API 地址、模型和密钥，
自动验证基础对话与工具协议，通过后启动真实模式。默认已按用户指南设置 lynwe 接口、
deepseek-v4-flash 和 max_tokens；Windows 密钥使用账户加密保存。修改配置双击 Configure.cmd。
详见 [本地配置向导](docs/local-launcher.md)。

交互界面默认显示**实时任务树**：模型实际创建的子 Session、职责、父子关系、运行/等待/
完成/失败状态，以及正在进行的模型请求数。直接输入自然语言目标即可观察，无须反复输入
`/sessions` 或 `/status`。长职责和完整 ID 可用 `/tasks` 展开。详见 [实时任务界面](docs/live-tasks.md)。

原始需求完整保存在 [PROJECT_SPEC.md](PROJECT_SPEC.md)，逐项交付映射见
[验收映射](docs/acceptance.md)，Runtime 规范验收记录见 [验证报告](docs/validation.md)，
本次配置向导验证见 [向导验证报告](docs/launcher-validation.md)。
第二轮逐条复核、复现问题与修复记录见 [规范审查](docs/spec-audit.md)，逐行证据见
[检查索引](docs/spec-audit-checklist.md)。该历史记录对应 0.1.2（增加本地配置与启动向导）。

```mermaid
flowchart TD
    User[CLI / Channel] --> Agent[Persistent Agent identity and policy]
    Agent --> Main[Main or Control Session]
    Main --> Loop[Universal Agent Loop]
    Loop --> Model[Mock / OpenAI-compatible Provider]
    Model --> Tools[Typed Tools / Session RPC]
    Tools --> Child[Root / Child Sessions: same Loop]
    Tools --> Collaboration[Artifacts / Scoped Memory / Skills / Workspace]
    Loop --> State[SQLite: Runs / Messages / Events / Checkpoints / Waits / Outbox]
    Child --> State
```

## 核心概念

| 概念 | 定义 |
|---|---|
| Agent | 长期身份、指令、Memory Namespace、权限策略与 Session 集合 |
| Session | 可恢复的状态空间、目标、局部历史、独立工作目录与上下文边界 |
| Run | Session 的一次执行；完成一次 Run 不会完成或删除 Session |
| Context | 为某次推理组装的有界输入，并非全部历史 |
| Skill | 可按需加载的程序性知识，不能授予权限 |
| Harness | 可靠执行基础设施，不是另一个认知规划器 |

没有强制 Intent Router、DAG、Plan-Execute-Reflect 或每轮额外模型审查。
这样可以直接利用更强模型的规划能力，同时由确定性程序守住硬边界。

## 安装

Windows PowerShell，在本项目目录执行：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

本次环境的 Python 在 D:，也可使用已安装的 uv：

```powershell
$env:UV_CACHE_DIR = 'D:\LSR\.cache\uv'
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

本项目默认把数据库、工作区、测试临时文件和 Benchmark 放在当前目录的 `.lsr/`。
在 `D:\LSR` 启动即可保持这些数据在 D:。依赖缓存请同样显式设为 D:。

## 无 API Key 的最小 Demo

```powershell
python -m lsr --mock --demo direct
python -m lsr --mock --demo parallel
python -m lsr --mock
```

第一个命令直接回复，不创建子 Session。第二个执行确定性轨迹：

```text
Main -> spawn(SQLite), spawn(asyncio), spawn(Skills)
     -> wait([runA, runB, runC])      # 释放执行容量
Children -> artifact.write -> final
Main -> artifact.read x 3 -> final
```

Mock 只验证给定模型决策的执行机制。普通自然语言输入返回明确标记的 Mock 回显；
`/demo` 执行脚本化研究轨迹。它不联网调研，也不能证明真实模型的规划正确率。

## 配置与真实 Provider

```powershell
Copy-Item config.example.toml config.toml
# 编辑 config.toml: llm.provider="openai"，model 设为实际可用模型
$env:LSR_API_KEY = '你的密钥'
python -m lsr --config config.toml
```

支持 `LSR_MODEL`、`LSR_BASE_URL` 覆盖；Secret 仅由 Provider 从环境变量读取。
`.env.example` 是说明文件，不会自动载入。缺少密钥会明确失败，不会伪造真实响应。
配置文件相对路径以**启动工作目录**为基准；Settings 拒绝未知配置和非正并发限制。

真实传输使用 httpx 的 Chat Completions 接口，支持工具 ID 对应、Usage、有限瞬态重试、
指数退避、Jitter、Retry-After 和请求超时。
`output_token_parameter` 默认为 `max_completion_tokens`，旧兼容端点可设为 `max_tokens`。

对于明确只需 JSON 对象的应用，可在 `[llm]` 中设置 `response_format = "json_object"`，
由兼容服务约束输出格式；任务指令也应明确要求 JSON。默认不启用，不根据任务文字自动切换。
这向服务申请格式约束，不验证事实或工具编排；服务拒绝参数时直接报错，不静默降级，
实际输出及工具行为仍须验证。
2026-11-25 对当前配置服务的实测中，JSON 模式的原生工具调用预检未通过；带工具任务保持默认关闭，
不能把纯 JSON 文本形式的“工具调用”当作原生 `tool_calls`。完整诊断见实测报告。
接口依据：[官方 Chat Completions 文档](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)。
早期验收只验证 HTTP Mock；后续已使用本机保存的加密凭据完成真实接口与成对测试，
结果和限制见 [真实模型报告](docs/real-v1-v2.md)。密钥不写入报告。

Agent 初次启动时由配置创建并持久化；重启保留已存储身份及策略。
修改已有 Agent 的权限应通过可信宿主程序更新持久化策略，不会由 LLM 自动应用。

## CLI 与后台执行

```text
> /help
> /sessions
> /status
> /inspect SESSION_ID
> /cancel RUN_ID
> /resume RUN_ID
> /artifacts
> /demo
> /exit
```

自然语言交给模型，管理命令调用确定性 RPC。输入线程不会等待后台 Run 完成。
Main 忙碌时，新的请求进入普通 Control Session；仍使用同一个 Agent Loop，模型可通过
`session.list/send/cancel` 判断如何协调。请求与回复由 Correlation ID 关联。
标准输出可能与交互提示符交错；这版没有 TUI。`--message "文本"` 支持单次请求。

进程退出会停止计算并保留安全恢复状态。重启恢复 QUEUED、INTERRUPTED、WAITING；
真正的 SUSPENDED 需要 `/resume`。后台执行不意味着进程退出后继续占用计算资源。

## Python API

```python
import asyncio
from lsr import AgentRuntime


async def main():
    async with AgentRuntime() as runtime:
        session = await runtime.create_session("Analyze a project")
        run = await runtime.send(session.id, "Start with the supplied requirements")
        await runtime.wait([run.id])
        print((await runtime.store.run(run.id)).result)


asyncio.run(main())
```

`create_session/send` 是可信宿主入口；模型仅获得带 Runtime 注入身份的工具。
自定义工具注册 `ToolDefinition`，提供 Pydantic 参数类型、异步 handler、权限、
副作用分类、并发安全性和超时。未显式标为安全的写操作串行执行。

## Skills、RPC、Memory 与 Artifact

内置 Skill 位于 `src/lsr/skills/builtin/*/SKILL.md`，随 wheel 打包。
初始上下文只有名称、描述、版本和哈希；`skills.load` 才加载完整正文。
主 Session 默认获得精简编排提示。配置 `skills.directory` 可增加自定义 Skill，
格式见 [Skills 文档](docs/skills.md)。

V2 的并行指导现在强调及早委派可独立交付的实质工作；每次推理提供容量、剩余时间和预算快照。
策略、工作区边界及真实模型验证方法见 [主动委派说明](docs/autonomous-delegation.md)。

内置工具包含 Session 生命周期、Artifact、Memory、Skills、Context Compaction 和文件操作。
内部名称 `session.spawn` 映射为模型可用的 `session_spawn`，冲突会在注册时拒绝。
完整参数、返回 Schema 和语义见 [RPC 文档](docs/rpc-specification.md) 与
[机器可读契约](docs/rpc-schema.json)。例如模型可以发出：

```json
{"name":"session_spawn","arguments":{"title":"Investigate storage","objective":"Compare persistence options and produce a concise artifact","kind":"child","start":true}}
```

Child 不继承父级完整历史，只接收显式目标、约束、结构化 Context 和 Artifact 引用。
V2 默认向模型提供精简的 `session.delegate`：短目标批量创建，默认在同一次工具调用中等待并返回成果，
等待释放执行和工具容量；`wait=false` 支持先返回 IDs 再推进本地工作。传统 spawn/batch RPC 保留，
关闭 `compact_delegation` 可恢复其完整模型 Schema。
Artifact 是 SQLite 中不可变的版本化文本/JSON，包含生产 Session/Run、内容哈希和大小；
可从受控 Workspace 文件生成，并按字符范围读取。
Memory 通过受控 Namespace + Agent/Project/Session Scope 检索和写入，不会自动全量注入。

机器消费者可显式设置 `runtime.final_output_format = "json_object"`。运行时验证并规范化唯一有效的
JSON 对象，保留模型原文；损坏、多对象、重复字段或非有限数值会失败，不猜测或补写事实。
该契约不改变 Provider 的原生工具协议，也不增加 JSON 修复模型调用，默认文本输出保持兼容。

## 测试、示例、构建与 Benchmark

```powershell
ruff check .
ruff format --check .
pytest -q
python examples/direct_execution.py
python examples/multi_session.py
python examples/parallel_delegation.py
python examples/recovery.py
python scripts/export_rpc_schema.py
python -m build
python -m benchmarks.runner --repetitions 3 --output reports/mock-benchmark.json
# 可选真实评估：会产生模型费用，需要模型配置和密钥
python -m benchmarks.runner --real --config config.toml --repetitions 1 --output reports/real-benchmark.json
```

Benchmark 覆盖直接任务、独立研究、依赖步骤、长上下文、任务路由和故障恢复。
比较单 Session 顺序策略与模型驱动多 Session 策略；以固定答案而非模型自评判断成功。
记录成功率、延迟 P50/P95、LLM/Tool 次数、估算或实际 Tokens、Session 数、最大活动并发、
失败率、重试、恢复和有标注的路由准确率。详见 [Benchmark 说明](benchmarks/README.md)。

## 当前限制与安全边界

- 单进程 Runtime；通过 OS 文件锁拒绝多个运行实例共同调度同一个数据库。
- Session/Workspace 是逻辑隔离，**不是 OS Sandbox**。路径检查不能抵御能同时修改宿主
  文件系统的恶意进程造成的所有竞态。默认未实现 Terminal，不提供任意 Shell 工具。
- 同 Agent 默认可发现、协调该 Agent 的其他 Session；可由可信宿主设置
  `allowed_session_ids` 限制跨 Session 访问。跨 Agent、未授权 Memory Scope 均拒绝。
- 不承诺外部副作用 Exactly-once。非幂等工具在崩溃、超时或异常后可能需要人工确认；
  仅可信宿主可调用 `resolve_tool(record_id, confirmed_result=...)`，之后再恢复。
- Token 估算不是准确计费硬上限。响应 Usage 超配会计入并停止后续工作；丢失的响应按
  已预留估算和输出上限保守结算。Run 预算不会自动转换为货币预算。
- 大型最新工具结果若超过必要上下文上限会明确失败；应采用 Artifact 分页。
- 当前仅 CLI Channel；无 HTTP Server、分布式 Worker、Vector DB 或外部聊天平台集成。
- CLI Outbox 是至少一次交付：打印成功、确认前崩溃可能导致重发，Correlation ID 可去重。

后续可扩展隔离进程/容器 Sandbox、远程 RPC Transport、更多 Channel、模型专用 Tokenizer
和可选语义检索；这些不属于本次已实现的 MVP 功能。

更多设计说明：[架构](docs/architecture.md)、[Session](docs/session-specification.md)、
[并发](docs/concurrency.md)、[恢复](docs/recovery.md)、[安全](docs/security.md)、
[决策记录](docs/design-decisions.md)。


