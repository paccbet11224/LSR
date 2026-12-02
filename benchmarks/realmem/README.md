# RealMem：项目工作 Session 持续复用最小方法

原生工具自主编排的完整评测入口现见 [AUTONOMOUS.md](AUTONOMOUS.md)；下文仍描述原有受控原型。

定位更新：本版保留为固定两阶段的受控流程原型，尚不作为模型自主组织工作的主方法。
后续自主版本的边界见 [LLM-native 设计说明](../../docs/llm-native-design.md)。

这是研究适配器，不修改 `src/lsr` 的主架构。所有模型推理仍经过同一个 AgentRuntime
Agent Loop；Session、Run、原始消息、Usage、恢复与输出 JSON 校验由现有 V2 提供。

上游协议固定为 [RealMemBench 67afd089](https://github.com/AvatarMemory/RealMemBench/tree/67afd0891d603adcc4458ff0449df306ef296b7a)。
已核对 `eval/eval_mem0.py`、`eval/run_generation.py`、`eval/compute_llm_metrics_for_realmem.py`
以及一份真实数据的结构。没有改造原任务、重新生成答案或利用隐藏项目标签。

## 方法与边界

```mermaid
flowchart TD
    E[按原顺序读取 RealMem 会话] --> Q[先处理本会话的全部查询]
    Q --> R[模型根据问题和已有目录选择项目]
    R --> A[临时回答 Session 读取已提交状态快照]
    A --> O[保存候选回答，不更新工作记忆]
    O --> I[全部查询完成后，读取完整会话正文]
    I --> P[模型选择既有项目或命名新项目]
    P --> W[继续该项目的工作 Session]
    W --> C[验证状态补丁和来源，原子提交]
    C --> E
```

每个事件通常有两次模型请求：一次项目选择，一次状态更新或回答。父任务没有第三次汇总。
这里的选择阶段是适配器规定的实验流程，模型返回项目选择 JSON，宿主执行创建或复用。
它**不是自主调用 `session.delegate` 的实验**：报告明确标记
`routing=model_decision_host_dispatch`、`native_delegation_calls=0`。
项目是否选择正确，需要真实模型实验，不能由单元测试证明。

工作 Session 在同一项目的多个已完成会话之间保留原生历史，连续创建不同 Run。
查询 Session 则是短生命周期、只读的状态视图；它不会获得项目工作 Session 的完整历史，
也不会把自己的问题和生成回答写回记忆。这样同一个 RealMem 会话内的多个查询使用相同
的已提交事实，避免上一个测试问题或模型回答变成下一个问题的额外记忆。
本版直接研究**状态维护阶段的上下文复用**，尚未实现查询时重新激活历史工作 Session 推理。

## 时间边界和输入字段

原始输入格式为 `{"_metadata":...,"dialogues":[...]}`，每段使用 `dialogue_turns`。
按文件中的顺序处理，禁止跳到未来的会话。当前会话所有 `is_query=true` 的 User 消息
先独立查询此前已完成会话的记忆；之后才观察当前会话全文。

模型只能看到：

- 当前查询的 `content`，或已完成会话的 `speaker/content`。
- 适配器分配的不含项目名称的来源编号，如 `s0001:t0002`。
- 先前模型生成的项目目录、已提交状态及其对应原文证据。

`session_identifier`、`session_uuid`、`topic`、`category_name`、`session_type`、
`extracted_memory`、`memory_used`、`memory_session_uuids` 和人物元数据不进入模型。
`current_time` 也不作为额外输入提供，与所核对的上游查询/写入入口保持一致。
历史 Assistant 正文在其会话完成后属于合法观察；当前查询的参考回答不会提前暴露。

项目 ID 由宿主在模型决定新建后顺序分配，不能从数据的真实项目标签取得。
一个观察事件只更新一个主要项目，可同时更新共享约束；查询可以选择最多四个已存在项目。
跨项目写入、项目合并和自动拆分暂未实现。不要将这个最小方法描述成完整记忆系统。

## 状态与持久性

项目事实和共享事实采用稳定 key + set/delete 补丁。每次变化有版本、当前值、来源、
观察会话编号；删除保留 tombstone，旧值保留在事件日志中。所有变化必须引用本次新增
会话中的来源，原子提交前会检查引用、重复键、Schema 和容量。
这些检查证明来源存在和时间合法，不证明模型提取出的事实在语义上正确。

最多 32 个项目，每个项目/共享区域最多 128 个 key，单次最多 32 条变化。
单个事实文本最多 2000 字符，状态快照最多 100000 UTF-8 字节；超限明确失败。
仍受 Runtime 的模型上下文和输出预算限制。原生历史可按 Runtime 规则裁剪，结构化状态
不被静默丢弃。对于更长数据，需要后续研究有预算的压缩和检索策略。

适配器在同一个 SQLite 中使用 `realmem_*` 表保存游标、状态、来源、阶段记录。
完成阶段通过稳定 Run 身份复用；在推理完成与状态提交之间退出，再运行不会重复创建
工作 Session、调用已完成的模型阶段或重复增加事实版本。显式失败保留且停止，不能
通过 `--resume` 静默重试。数据、条件、配置、提示或实现源码变化要求新的实验目录。
CLI 在验证恢复绑定前阻止 Runtime 重新调度推理。

## 对照条件

| mode | 项目记忆格式与模型路由 | 状态更新的工作上下文 |
|---|---|---|
| `project_reuse` | 相同 | 每个推断出的项目持续复用自己的 Session |
| `shared_worker` | 相同 | 所有项目共用一个持续工作的 Session |
| `fresh_worker` | 相同 | 每次状态更新新建 Session，不保留推理历史 |

三组保持相同的项目分桶、共享状态、合法观察、路由和查询流程。
`shared_worker` 是**单工作上下文对照**，由于三组均有短生命周期的路由/回答 Session，
它不等于严格意义上全程仅创建一个 Session。报告不可将其冒称为此前的 single_session 条件。
真正的长上下文/RAG/MemoryOS 等强基线属于后续正式实验。

本版串行消费因果事件，不以并发加速为目标。要比较完整质量和速度，需要后续真实模型
配对实验；Mock 只证明给定模型决策能够正确落到执行机制。

## 无费用运行

从仓库根目录执行，新文件都留在 D:。输出目录需为空。

```powershell
.\.venv\Scripts\python.exe -m benchmarks.realmem run --demo --mode project_reuse --output reports/realmem-demo
.\.venv\Scripts\python.exe -m benchmarks.realmem run --demo --mode shared_worker --output reports/realmem-shared-demo
.\.venv\Scripts\python.exe -m benchmarks.realmem run --demo --mode fresh_worker --output reports/realmem-fresh-demo
.\.venv\Scripts\python.exe -m benchmarks.realmem run --demo --mode project_reuse --output reports/realmem-demo --resume
```

Demo 包含旅行/装修两个项目、五段观察、四个查询，模拟项目回访和预算从 1000 到 1500 的更新。
第三段的两个查询都必须看到之前的 1000；之后的查询才看到 1500。三组的脚本回答相同。
每组共 18 次本地 Mock 推理，没有外部模型请求。它不是 RealMem 能力分数。

验证用户提供的上游数据，不进行任何模型调用：

```powershell
.\.venv\Scripts\python.exe -m benchmarks.realmem validate --input PATH_TO_REALMEM_JSON
```

本地已下载并验证一份固定版本数据：
`.cache/realmem/67afd0891d603adcc4458ff0449df306ef296b7a/Kenta_Tanaka_dialogues_256k.json`。
191 段会话、153 个查询；仅格式验证，未用真实模型评测。
原文件 SHA256：`b8fe2e606db96dbce1ffa0ab7c21b23ce83d4b5d472d80cd4bd23cd8a259d397`。
数据不复制进适配器源码或测试夹具。

## 真实运行与导出

入口要求同时提供 `--real --input ... --config ... --output ... --max-calls N --max-tokens N`。
只有获得相应实验预算授权后才应执行。没有默认的付费请求额度；本次实现未启动真实运行。
所有路由、更新、回答和 HTTP 重试共享同一个持久化请求/Token meter，恢复时不得重置额度。
发送前保存预留，未知 Usage 保留预留；报告中的实际费用依据 `meter.json` 的 HTTP 记录。
Token 预留沿用现有真实实验器的估算方法，不能替代服务端 tokenizer/用量核对。
为了稳定预留和复现实验，应在配置中固定模型服务、temperature、上下文和输出上限。

输出：

- `state.sqlite3`：原始模型消息、所有 Run、状态版本与来源记录。
- `report.json`：完整/失败状态、配置和代码身份、实际工作 Session/Run、复用次数、全部阶段 Usage。
- `trace.jsonl`：原生 Runtime 事件。
- `generation_results.json`：按问题文本组织，供上游 QA scorer 对接。
- 真实运行还有 `meter.json`；Usage 不明与失败尝试不会被删除。

上游 QA 脚本按问题文本匹配，而非单纯按 Q-ID。导出会拒绝重复问题文本，避免静默覆盖。
导出的记忆来自状态快照，没有向量检索排序；`rank` 只是输出顺序，不能据此报告官方
Recall@k/NDCG@k。QA grader 的实际执行及人工抽查尚未完成，`official_quality_scores=null`。
本版没有宣称与官方 Top-20 memory/Top-5 session 输入设置严格等价。

正式对照应使用按人物/项目分组的开发与保留数据，冻结适配器后再评测。计时包含路由、
记忆维护、查询与回答；同时报告完整工作量的成本和查询延迟。失败保留在分母中，不能
只比较成功样本或把预算截断当作提速。
