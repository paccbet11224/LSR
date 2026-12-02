# Checkpoint 与 Recovery

Checkpoint 保存 run/session ID、消息位置、Context Revision、未完成工具 ID、Wait Condition
引用和 Budget Usage。它恢复可观察状态，不声称恢复模型内部隐藏计算。
历史和工具记录是恢复事实来源，Checkpoint 提供安全边界审计，而非重写整段历史。

| 中断位置 | 恢复方式 |
|---|---|
| 入队后、运行前 | QUEUED 重新 Admission |
| 请求发出前/响应尚未提交 | RUNNING -> INTERRUPTED -> QUEUED；未知 Token 保守结算 |
| Tool-call assistant 已提交 | 先执行持久化工具意图，之后才发新请求 |
| 只读/幂等工具执行中 | 可至少一次重放，不保证外部系统 Exactly-once |
| 非幂等工具已经开始但结果未确认 | UNKNOWN；挂起，停止自动恢复 |
| 工具结果已提交、协议消息未提交 | 使用确认结果补齐消息，不重放工具 |
| Parent 正在 WAITING | 读取原目标 IDs、mode、绝对 deadline，重新注册通知 |
| 最终输出已提交、CLI 尚未确认 | 读取持久化 channel_outputs Outbox，至少一次交付 |

spawn/send、Artifact 和 Memory 内置写工具用稳定调用记录 ID 或显式 idempotency_key 防重。
相同显式幂等键代表相同操作，不应更换参数后复用。File.write 原子替换相同内容，可安全重放；
文件本身与数据库记录不形成跨系统事务。Artifact 内容直接存在 SQLite 内，使写入本身原子。

未知外部副作用处理：

```python
# 仅可信宿主。先在外部系统核对真实结果，再提供已确认的结果。
await runtime.resolve_tool(tool_record_id, confirmed_result={"receipt": "verified"})
await runtime.coordinator.resume(run_id)
```

resolve_tool 没有注册为模型工具。不能让模型自称“未发生副作用”来解除 UNKNOWN。
超时、异常、取消或进程崩溃都可能使非幂等操作不明确，DB Checkpoint 不能撤销外部行为。
Run 的 cancellation 是 best effort，已提交外部效果由外部系统处理。

恢复不会自动重启真正 SUSPENDED 的 Run；resume 校验状态、未知调用、资源与截止时间。
资源预留在 terminal 子树结算，未完成后代继续保留 cap。过期恢复 Run 会明确失败或拒绝恢复，
不会静默获得新时间窗口。多个进程不能同时调度同一数据库。

最终回答、返回 Usage、SUCCEEDED、Outbox 和预算结算现在在同一事务提交，消除了已收到回答但
尚未完成 Run 时崩溃的窗口。WAITING 的条件、状态和 Checkpoint 也在同一事务中提交。
恢复时校验 Checkpoint 的 Run/Session 归属并记录 checkpoint.restored。resume/suspend 的 RPC
重试根据稳定调用记录返回原始确认结果，不能重复增加 attempt 或重复恢复。

Schema 通过包内编号 SQL 事务升级，当前版本为 3；从 1/2 升级保留历史。打开更高版本的库会在
初始化表之前拒绝，失败必关闭连接。受控线程和应用清理等待真实操作结束，再释放锁及 DB lease。


## V2 持久化恢复

第三次迁移新增 run_dependencies 与 provider_requests。依赖阻塞 Run 在启动时重新检查前置终态，
不要求父模型再次调用；配额窗口保留跨重启记录，未知 Usage 保留原预留直到窗口自然到期。
Batch 的全部 Child/Run/预算/依赖/幂等结果同事务提交：回滚则零创建，提交则可重放返回同一批。
新 spawn/batch 对同 key 不同内容返回 conflict。旧 V1 的持久化 spawn 参数可在恢复时补齐指纹，
并由既有预算边补齐 Parent Run ID；没有持久化原参数的旧宿主幂等记录安全拒绝，需宿主迁移。

混合工具批次：每调用单独提交结果；wait 保存独立条件/Checkpoint 并释放执行和 I/O 许可。
同批非冲突工具可完成，模型仅在整批结果按原顺序补齐后继续。多个 wait 在一批内顺序形成边界。
重启补齐已完成调用的协议结果，不能重做已完成的非幂等写；未确认外部副作用沿用 UNKNOWN。

## 0.2.1 复核修正

wait 完成快照保留到对应 Tool Result 同事务提交，恢复不会改变已经得到的超时/部分结果，也不重复扣已完成等待的工具预算。WAITING/QUEUED 的混合批次存在 UNKNOWN 时转为可恢复的 SUSPENDED，不丢弃原等待边界。畸形历史参数不会阻止启动。scope/cascade 取消在一个事务中发现范围、验证权限、关闭 admission，再停止任务和释放资源；Task API 等待清理。详见 v2-audit.md。
