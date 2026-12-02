# Reproducible runtime profiles

`Settings(profile="lsr_v2", feature_flags={...})`，或配置文件顶层 `profile = "lsr_v2"`。
独立开关放 `[feature_flags]`，未知名称启动时拒绝。

| Profile | Session 并发 | 工具并发 | 委派 | Batch/依赖 | V2 指导/公平调度 |
|---|---|---|---|---|---|
| single_sequential | 1 | 顺序 | 禁止 | 禁止 | 关闭 |
| single_parallel_tools | 1 | 安全并行 | 禁止 | 禁止 | 关闭 |
| multi_sequential | 1，等待仍释放 | 安全并行 | 允许 | 禁止 | 关闭 |
| lsr_v1 | 配置容量 | 安全并行 | 允许 | 禁止 | 关闭 |
| lsr_v2 | 配置容量 | 资源感知并行 | 允许 | 允许 | 开启 |

`lsr_v1` 源自现存 0.1.2，不称为重建历史版本。历史源码快照为
`benchmarks/baselines/lsr-v1-0.1.2.zip`，哈希清单为同目录 `v1-manifest.json`。
原基线已具备 Session 并发、并行安全读取、持久化 wait 与单 Worker 防死锁、预算和权限。
当前 `lsr_v1` 在共用的修正执行引擎上运行；严格历史复现可解压快照。

| 独立开关 | 关闭后的实际行为 |
|---|---|
| batch_spawn | 工具 Schema 不暴露 batch，直接 RPC 也拒绝 |
| eager_dispatch | spawn 到当前工具批次结束才 dispatch；wait 仍可唤醒保证进展 |
| dependency_dispatch | spawn 不接受非空 depends_on |
| parallel_tool_calls | 当前模型工具批次按顺序执行 |
| parallel_sessions | Run 执行段容量为 1 |
| rate_limit_aware | TPM 保留整笔估算至窗口结束，不提前复用 Usage 释放的额度 |
| parallelism_skill | 不自动注入并行指导；可显式按需加载 |
| direct_session_collaboration | 禁止 Child 直接给 sibling 发新 Run；授权依赖/成果读取仍可用 |
| priority_scheduling | FIFO；关闭优先级、Aging、解阻塞提升和检查点公平让出 |
| delegation | 隐藏 delegate/spawn/batch/send，RPC 边界禁止新委派 |
| compact_delegation | 隐藏精简 delegate 工具，恢复模型可见的完整 spawn/batch Schema；传统 RPC 始终保留 |

`compact_delegation` 默认仅 V2 开启；delegate 同时要求 `session:spawn`、`session:wait`，也受
batch_spawn/delegation 开关约束。等待部分不占执行/工具/控制容量，创建部分仍通过控制容量 admission。

配置的 RPM/TPM、预算、权限、路径、Single Writer、恢复约束始终生效，Profile 不能关闭硬边界。
V1 共用的修正包括有序写者、资源访问协调、配额保护及新增 Schema 迁移。
比较保持同模型、基本指令、任务工具和总资源限制；Skill 差别是显式的 Profile 变量。
`single_*` 的“一执行 Session”指一个任务的执行空间；可承载各自隔离的独立请求，执行段仍顺序调度。
未实现自适应模型选择、分布式 Worker 或推测执行。
