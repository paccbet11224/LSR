# 需求交付映射

本轮完整逐条复核以 [原文逐行索引](spec-audit-checklist.md) 和 [24 类修复记录](spec-audit.md)
为准；本页为功能层级的导航，不能替代逐项证据。实际运行结果见 validation.md。

原始规范：`PROJECT_SPEC.md`。以下按 MVP 责任列出实现位置与实际测试入口，具体通过数与
命令以 validation.md 为准。不是将每条测试都当作真实模型能力证明。

| 需求 | 实现 | 自动化证据 |
|---|---|---|
| Agent 持久化，Session/Run 分离 | models.py, app.py, storage | test_runtime, test_recovery_provider |
| 通用 Agent Loop，Mock/真实兼容 Provider | app.execute, providers | direct、HTTP Mock/retry/key tests |
| Session 发现、spawn/send、inspect、归档 | rpc, schemas, contracts | test_runtime、test_tools_security_context |
| wait all/any/timeout，释放容量，循环检测 | coordinator.py | test_concurrency，包含所有 Parent 等待与单 Worker |
| Single Writer，排队输入，Control Session | coordinator, receive, context | same_session、busy_main、input_order |
| 取消/超时/安全边界暂停恢复 | coordinator, checkpoint | deadline、queued_deadline、suspend_resume、cancel_cascade |
| Tool Schema/权限/错误/协议配对 | tools.registry, app.execute_batch | validation、parallel_tool_budget、stable_result_order |
| Session 隔离与上下文裁剪 | context.py | isolation、current_run_trimming、context_overflow |
| Memory 按需检索、Scope、受控写入与版本 | rpc.memory_* | memory_crud、private_scope、cross_agent |
| Artifact 不可变版本、来源、hash、分页、文件引用 | rpc.artifact_* | concurrent_writes_slices_file_refs、scoped_access |
| Skills 发现/元数据/正文/版本/哈希 | skills loader, builtin | progressive_skills；wheel 打包检查 |
| Workspace 路径/链接/大小/原子替换 | tools.workspace | traversal、真实 Windows Junction/symlink 边界 |
| 多维预算、子树预留结算、递归限制 | budget.py, RPC | atomic_budget、recursive_child_count、invalid_budgets |
| SQLite、事务、约束、WAL、基础迁移 | storage, migrations | 所有真实临时 DB 集成测试、lease 测试 |
| Checkpoint、QUEUED/INTERRUPTED/WAITING 恢复 | recover, coordinator | recovery tests、真实子进程硬退出 |
| 不重复已确认工具/不盲重放非幂等工具 | tool_calls, resolve_tool | confirmed_result、pending_recovery、nonidempotent_timeout |
| 持久化事件、结构化安全日志、Outbox | events, channel_outputs | multi_subscriber、secret_logging、outbox_restart |
| CLI、示例、生命周期 | channels, examples | 实际 Demo/并发/恢复运行记录 |
| 六场景 Benchmark、JSON/CSV、真实模式可选 | benchmarks | 实际 Mock 评分；真实模式因无密钥未执行 |
| 源码/配置/依赖/打包/文档 | pyproject, config, docs | Ruff、pytest、wheel 安装验证 |

非 MVP 的分布式 Worker、HTTP/IPC Transport、外部聊天平台 Channel、Vector DB、可靠 OS Sandbox
和可选 Terminal 未实现。不是以空实现伪装已有功能。网络服务认证、容器隔离及磁盘总配额需要
后续按实际部署环境实现；详见 security.md。

