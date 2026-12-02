# LSR V2 acceptance map

原文：[LSR_V2_SPEC.md](../LSR_V2_SPEC.md)。现有 V1 文档不替代本次 V2 验收。

| 验收条目 | 实现证据 | 验证证据 |
|---|---|---|
| 同 Loop；LLM 自主委派 | app.execute、RPC、无 Router/Planner | 原 test_runtime、Mock direct |
| Request/Session 并发 | receive、Coordinator、Control | 原 concurrency、V2 control checkpoint、A |
| 工具安全并行 | registry 资源冲突、execute_batch | V2 resource_writes、原结果排序、E/F |
| 原子 batch spawn | RPC 单事务检查/预留/创建 | V2 atomic_idempotency、all_or_nothing |
| Ready 及时执行 | dispatch_created、容量与公平让出 | V2 dependency_start、A/B |
| 依赖自动派发 | run_dependencies、readiness | V2 failure propagation、B |
| 等待释放资源 | Coordinator.wait、checkpoint | 原 capacity=3/1；V2 mixed_wait=3/1 |
| Nested 无死锁 | 等待/依赖/Writer 统一图 | 原循环测试、V2 wait_graph、D |
| Single Writer | owners、前序 Run 检查 | 原 same_session/input_order |
| 层级预算/原子预留 | budget.reserve/remaining/settle | 原 races、V2 batch rollback |
| 共享 RPM/TPM | gateway、provider_requests | V2 quota/reconciliation、G |
| 权限不受模型控制 | 身份注入、RPC 校验、grants | 原安全测试、V2 workspace grants |
| Context 隔离/有界 | ContextBuilder、协议组、contract | 原 context、安全、V2依赖成果 |
| Artifact 授权合作 | 版本/hash/来源/权限、export | 原 Artifact tests、CLI 导出 |
| 恢复避免重复效果 | UNKNOWN、工具意图、依赖/指纹迁移 | 原 recovery、V2 partial_mixed/legacy |
| V1/V2 可复现 | ZIP/hash、五 Profiles | v1-baseline-junit、V2 profiles |
| Flags 改变行为 | profiles、RPC 拒绝、Gateway 结算 | V2 profiles/unknown_flag/hard_rate_limit |
| Headless API/CLI | TaskAPI、channels.headless | V2 headless_waits、真实 Mock CLI |
| 跟踪分析 | events、tool.execution、tracing | JSONL、A–G 轨迹 |
| 自动测试执行 | pytest + Mock，无密钥 | reports/v2-audit-final.xml |
| 合成实际测量 | synthetic，11 variants × 3 | reports/v2-audit-synthetic.json |
| 文档符合实现 | architecture/concurrency/recovery/API/profiles/tracing | v2-validation.md |

P2 未实现；没有强制认知 Workflow、额外 Review LLM、角色框架、全量 DAG 规划器或微服务。
最终数量、测量值和环境限制见 [V2 验证报告](v2-validation.md)。

第二轮审查与 34 项新回归证据见 [v2-audit.md](v2-audit.md)，1009 条原文非空文本行的追溯索引见 [v2-audit-checklist.md](v2-audit-checklist.md)。索引不是独立测试数量。
