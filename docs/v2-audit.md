# LSR V2 第二轮严格复核

对照用户原 TXT 的 26 节重新检查代码、状态持久化和实际执行行为。原件
`C:\Users\lenovo\Desktop\开发v2.txt` 与项目 `LSR_V2_SPEC.md` 的 SHA-256 相同：
`157502052fd101018e476bc1eb6e256e18015ccb40a54c766bfa1d297650e027`。
逐行原文与证据索引见 [Markdown](v2-audit-checklist.md) / [JSON](v2-audit-checklist.json)。

本轮确实发现上一轮未覆盖的缺陷。最初新增复现为 8 failed / 1 passed，证据
`reports/v2-audit-before.xml`；另一个 Windows Artifact Hash 复现为 1 failed，证据
`reports/v2-audit-hash-before.xml`。索引行数不计作测试数，已有测试通过不代表没有崩溃窗口。

| 问题 | 修复后的行为 | 行为证据 |
|---|---|---|
| 历史 spawn 的畸形 JSON 使整个 Runtime 重启失败 | 指纹迁移将解码和 Schema 校验一起包在错误边界内；保留原错误历史，跳过无效旧参数 | `test_bad_historical_spawn_arguments_cannot_block_restart` |
| wait 已返回，但 Tool Result 未提交时崩溃，会丢失原超时/部分结果 | 以持久 Tool Record ID 保存完成快照；恢复返回原快照，Tool Result 提交后同事务清理；恢复已完成等待不再次收费 | `test_wait_result_survives_crash_before_tool_result_commit`，含工具预算恰好耗尽场景 |
| 混合 wait 与非幂等写中断，被误判为不可恢复失败 | WAITING/QUEUED/INTERRUPTED 可安全转 SUSPENDED；UNKNOWN 经可信确认后恢复等待，已确认效果不重放 | `test_unknown_parallel_write_during_wait_remains_resumable_after_restart` |
| 等待完成后重新排队期间，同批其他工具可能看到暂时 QUEUED | 保持 WAITING，取得执行许可后原子恢复 Writer 状态；整个批次仍按原调用顺序补齐 | 原混合批次与本轮恢复测试 |
| scope/cascade 逐个取消时，可在两次取消之间创建遗漏后代；权限复核也不原子 | 同事务发现完整范围、验证所有权限并关闭各 Run admission，再取消活跃操作；可信 Task API 等待清理 | `test_atomic_scope_cancel_closes_concurrent_delegation_admission`、原 cascade 权限测试 |
| 限流等待持有 LLM 许可，阻塞本可合法运行的小请求 | 以尝试式配额 admission 获取许可；额度不足即释放；Retry-After/backoff 同样释放，真正发送前原子记录配额与预算 | `test_tpm_wait_does_not_occupy_llm_execution_capacity`、原 retry 配额测试 |
| Mock/缺失 Usage 的估算被记为真实 Provider 用量 | 未提供真实 Usage 时保留预留，不填 actual_tokens；事件显式标注估算；缓存计数仍单独保留 | Gateway 代码、共享 TPM/重试测试、TPM-only 合成场景 |
| 复用已有 Session 可绕过 Session 树深度限制 | 同时检查资金委派 Run 链的深度，admission 校验祖先预算；不会因路由到浅层 Session 重置委派深度 | `test_reused_sessions_cannot_escape_delegation_depth` |
| 发送者预算可覆盖被复用 Session 自身较小的预算上限 | 新 Run 同时受目标 Session、发送者剩余分配和父 deadline 限制 | `test_reused_session_retains_its_own_budget_ceiling` |
| 初次派发高优先级 Run 在首次推理前让出，实际反转优先级 | 首个工作单元前不让出；以后只给有效优先级不低于自己的 Ready 工作让出，保留 Aging | `test_priority_flag_changes_actual_dispatch_order`，开/关两组 |
| 持续到达的读操作可越过等待写者 | 冲突资源请求按到达顺序协调；不同资源仍可绕过阻塞，写者和取消的请求不会遗留 claim | `test_pending_writer_prevents_later_readers_from_starving_it` |
| 附件超限后遗留 Agent/Session，读取前也没有限制分配大小 | 校验和有界读取先于资源创建，在线程中执行；Agent 与 Session 创建同事务，Session 容量拒绝会回滚身份 | `test_invalid_input_does_not_leak_agent_or_session_capacity`、`test_session_limit_rejection_rolls_back_fresh_agent` |
| Windows 写文本自动转 CRLF，导出文件不匹配 Artifact Hash | 按原始 UTF-8 字节导出，保留不可变内容 | `test_exported_artifact_preserves_hashed_bytes_on_windows` |
| CLI 未传 profile 仍覆盖配置；不合法超时/相同结果与轨迹路径未拒绝 | 只有显式参数覆盖配置；拒绝非有限/负超时与结果/轨迹同路径 | `test_cli_honors_config_profile_when_no_override`、配置校验代码 |
| Trace 使用墙钟计算执行区间，校时后产生负耗时；Run 完成也可能因负 Usage 失败；重试漏算往返 | 同进程计量使用单调时钟；跨进程保留墙钟锚点；推理轮与实际含重试往返分别统计 | `test_trace_durations_use_monotonic_time_despite_wall_clock_jump`、`test_wall_clock_adjustment_cannot_break_run_completion`、原关键路径/重试测试 |
| G 中 RPM 与 TPM 同时限制，不能单独证明 TPM；E 未直接检查关联 | 增加 TPM-only 变体、独立配额断言和 E 结果标签关联；实际比较 A/E 顺序与并行中位耗时 | `reports/v2-audit-synthetic.json` |

此外，批量创建在创建事务内部复核 live permission，依赖失败传播改为迭代扫描，工具 timeout
配置拒绝非有限/非正值；补充独立开关实际上下文、派发和 RPC 行为测试。

关键死锁场景按原文单独再执行：三个 Parent 各创建 Child 并等待，容量分别为 3 和 1，
两组均完成，Parent 均等待并恢复，退出后 Worker 与资源 claim 清零。容量 3 使用同步屏障，
不把检查点让出的偶然进展当作 wait 正确性的证据。

## 适用范围与未宣称事项

P0/P1 继续使用一套 Agent Loop，未引入强制认知流程、固定角色拓扑、额外认知 Router 或 Review。
V1 源码基线和 139 项原始通过记录保留；共用的本轮安全/正确性修正也适用于 V1 profile。
P2 自适应模型、推测执行、分布式 Worker 等仍未实现，属于原文允许延后的项目。

本节原审查阶段仅以 HTTP Mock 验证 Provider。后续真实接口与成对评测见
[真实模型报告](real-v1-v2.md)，不据此承诺普遍质量保持或加速。
逻辑工作区不是 OS Sandbox；未知外部非幂等结果仍需可信操作者确认。
同进程时间使用单调时钟，跨进程墙钟偏移仍是追踪限制。未配置类型检查器，不声称通过了类型检查。

最终测试数量、实测中位数、构建与复现命令见 [最新验证报告](v2-validation.md)。

```powershell
python scripts/audit_v2_spec.py
python -m pytest -q --basetemp=.lsr/audit-reproduce --junitxml=reports/v2-audit-reproduce.xml
python -m benchmarks.synthetic --output reports/v2-audit-synthetic.json --repetitions 3
```
