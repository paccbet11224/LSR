# 开发.txt 第二轮逐条审查与修复

审查对象为用户桌面的原始 `开发.txt`，与项目内 `PROJECT_SPEC.md` 按字节核对。
逐行索引保留原行号、原文、章节、实现与验证证据：
[可读清单](spec-audit-checklist.md)、[JSON 清单](spec-audit-checklist.json)。
空白、分隔线与纯绘图字符不单独计为要求；目录示例、可选功能和未来实验目标不改写为 MVP 义务。
源码审查与自动化测试是两类证据，索引条数不等于测试数量。

本轮先为关键问题写复现测试，首次实测为 **8 failed、1 passed**，原始输出保存在
`reports/audit-before.txt`；随后修复并扩展验证。上一轮 68 项通过并不足以证明这些边界正确。
最终通过数、耗时和新 Benchmark 结果以 [实际验证报告](validation.md) 为准。

## 已修复问题

| 编号 | 规范章节 | 原问题与修复 | 证据 |
|---|---|---|---|
| A01 | 12.2、18、19 | 最终响应 Usage 已提交但答案/完成尚未提交时可丢失答案；改为答案、Usage、终态、Outbox 和结算同事务提交 | test_final_response_and_completion_are_one_transaction |
| A02 | 12.1、13 | 取消/失败历史中未配对的 tool calls 会污染后续请求；只在推理视图过滤不完整协议组，保留原始历史 | test_failed_history_does_not_inject_unpaired_tool_calls |
| A03 | 7.3、13 | 摘要位置可越过提前入库的下一次输入；增加逻辑 Run 摘要边界并始终保留当前输入 | test_compaction_keeps_early_queued_current_input |
| A04 | 15、23 | Infinity、布尔/字符串计数和文档的 max_tokens 配置别名处理不足；加入有限值和严格预算类型，支持 max_tokens 别名 | test_nonfinite_budgets_are_invalid、test_documented_max_tokens_configuration_alias、test_budget_token_counter_rejects_invalid_types_and_values |
| A05 | 8、22 | RPC 边界缺少参数重新校验和 Run/Session 身份一致性检查；执行边界现在验证二者，模型调用另检查 Run 仍在执行 | test_rpc_validates_identity_consistency_and_arguments、test_mutating_rpc_rejects_cancelled_runtime_caller |
| A06 | 8.3、22 | send 可间接使用超出可委派策略或更宽 Session 范围的目标；增加能力和访问范围的双重约束 | test_rpc_send_cannot_bypass_delegation_policy、test_explicit_session_scope_cannot_be_bypassed_through_send |
| A07 | 8.6、22 | 级联取消未逐一核对后代权限；取消前验证整个目标子树，验证失败不部分取消 | test_cascade_cancel_validates_all_descendant_permissions_before_mutation |
| A08 | 17、25、29 | 取消 to_thread 文件操作时线程可继续运行，锁/所有权却已释放；统一 cancellation-safe 线程边界，等待受控 I/O 真正结束 | test_file_thread_finishes_before_cancellation_releases_session、async_utils.py |
| A09 | 9、19 | 已成功的文件引用 Artifact 重放先读源文件，源文件删除后会失败；先读取稳定调用 ID 的确认结果 | test_artifact_idempotency_does_not_reread_deleted_source_file |
| A10 | 7、8.3、8.6 | 暂停 Session 无法排队新输入，取消暂停 Run 后 Session 可能永久挂起；允许暂停时入队，并在取消头 Run 后恢复可用状态 | test_cancel_suspended_run_reactivates_session_and_drains_queue |
| A11 | 8.5、14、19 | WAITING 边界没有包含等待条件的 Checkpoint；等待条件、状态和 Checkpoint 现在原子保存，并在恢复时校验和记录 Checkpoint | test_wait_checkpoint_records_its_persistent_condition、test_recovery_provider.py |
| A12 | 8.7、17.4、19 | resume/suspend 在结果提交前中断的重试语义不足；增加操作幂等记录，并检查 Checkpoint、剩余推理/工具预算及不明确调用 | test_resume_rpc_replay_returns_ack_without_resuming_twice |
| A13 | 14、20、28 | RUNNING 转换后等待 LLM 许可时缺少及时唤醒；补齐状态通知，等待图改为线性复杂度 DFS，避免密集依赖重复搜索 | test_waiting_for_llm_capacity_does_not_count_as_a_provider_call、test_concurrency.py |
| A14 | 14.1、17 | cancel/resume/suspend 错误绕过工具并发上限；现在只有等待 continuation 释放工具许可 | test_control_tools_respect_global_tool_limit |
| A15 | 15 | 等待 LLM 许可也被计为真实请求；改为获准后记账。已知子树超配现在传播到祖先，停止新兄弟工作 | test_waiting_for_llm_capacity_does_not_count_as_a_provider_call、test_known_subtree_overrun_stops_new_sibling_work |
| A16 | 18 | 只有固定建表脚本，缺少实际升级路径，拒绝未来 Schema 前还可能初始化表；新增事务迁移 v1→v2，先检查版本，异常必关连接 | test_migration_upgrades_v1_and_preserves_existing_data、test_future_schema_is_rejected_without_initializing_tables |
| A17 | 12.2、21 | 父 Run 结束时未随结果暴露仍活动的子 Run；保存完成时 child_runs 状态快照，CLI 明确显示，绝不替子任务标成功 | test_parent_completion_exposes_unfinished_child_status |
| A18 | 14.4、21 | Control Session 缺少必要交互索引；现在注入有界描述符、相关请求 ID/预览，并按 Channel/Conversation 保持主会话隔离 | test_control_context_contains_bounded_correlated_descriptors |
| A19 | 21 | CLI 每次启动新建管理 Session，在上限 1 时无法接受用户请求；改为复用现有授权 Session，空库直接建立 Main | test_cli_admin_does_not_consume_the_only_session_slot |
| A20 | 21、29 | CLI 缺少明确终态输出，单次调用遇到人工确认可一直等待，Windows Ctrl-C 可残留阻塞 stdin 线程；显示状态/子任务，遇挂起返回，原生控制台可取消且支持 UTF-16 字符 | test_windows_console_cancellation_does_not_start_executor_reader、test_windows_console_decodes_surrogate_pair、CLI smoke |
| A21 | 20、28 | 日志主要靠 CLI/关闭时刷出，大量事件可能漏刷或重放旧记录；增加生命周期管理的日志订阅者、并发锁与分批清空，启动从现有 cursor 继续 | test_secret_not_in_logs_or_context、EventBus 和生命周期验证 |
| A22 | 16、27 | 兼容 Provider 拒绝合法 null tool_calls；Benchmark 恢复场景在模型未到恢复边界时可长时间等待且未正确评分；兼容 null，并竞速检测完成/边界，未触发恢复明确失败，保留配置预算 | test_provider_accepts_valid_null_tool_call_array、test_benchmark_recovery_failure_is_scored_without_waiting_for_full_timeout |
| A23 | 25、29 | Provider.close 报错可能遗留 DB/文件锁；初始化、关闭及受控线程采用受管理的清理路径和嵌套 finally，重复关闭可安全等待 | test_provider_close_failure_still_releases_database_and_lease |
| A24 | 13、26.3、26.8 | 可选 Skills 目录信息可能挤占必要上下文，缺少按需读取和模型修正完整轨迹证据；可选元数据先裁剪，增加 Memory/Artifact 注入与 list→send→wait 修正 E2E | test_optional_skill_metadata_does_not_displace_required_context、test_memory_and_artifact_are_injected_only_after_explicit_tool_reads、test_model_discovers_and_corrects_existing_session_without_disturbing_other_work |

此外补充 Windows 保留设备名/歧义路径拒绝、Skill 文件读取前大小校验、spawn 有效超时回显、
非幂等工具超时与取消竞态下的 UNKNOWN 记录，以及 Mock Demo 在委派失败时如实报错。
修复没有引入认知路由器、固定 DAG、额外强制
模型审查、微服务或第三方 Agent Framework。

## 保留的明确边界

- OpenAI-compatible 协议使用 HTTP Mock 测试，用户没有提供本轮真实模型配置/密钥，未执行付费服务或真实模型 Benchmark。
- JSON-RPC/HTTP/IPC Transport、分布式 Worker、外部聊天平台、Vector DB 和 Terminal 是非 MVP 或可选功能，未假称已经实现。
- Workspace 是应用级边界，不能抵御所有恶意宿主文件系统竞态；并非 OS Sandbox。
- 外部副作用不承诺 Exactly-once；UNKNOWN 需要可信操作者确认。Outbox 是至少一次交付。
- child_runs 是父 Run 完成时快照；后续实时状态应通过 inspect/wait 查询。
- Token 估算不是准确计费上限。未来性能目标仍须真实评估，Mock 并发成功不代表模型规划必然正确。

审查前源码快照：`.lsr/audit-backup/before-audit.zip`。本轮修复版本为 0.1.1；构建产物和校验和位于 dist。

