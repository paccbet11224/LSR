# 并发

三个独立限制：Run 执行段容量、Provider 请求容量、活动工具容量。Session 不占据整生命周期
Semaphore。Session 单写者所有权是独立约束，WAITING 仍保留所有权但释放 Run 容量。

session.wait 不持有 LLM 或工具许可，也不持有 DB 事务。持久化条件后注册独立 asyncio.Event，
目标完成或取消触发通知；超时采用事件循环计时器。无忙轮询、固定 DAG 或额外 Scheduler 模型。
所有 Parent 都等待时，Child 仍可获取 Run 容量；单个 Worker 也支持 Parent/Child 协作。

恢复时重建持久化 Wait-for Graph。注册等待前检查显式循环、活跃祖先、自己以及同 Session
不能启动的排队后继。Coordinator 持锁串行 Admission，避免并发 submit 重复派发同 Run。
排队 Run 有独立截止时间计时器，即使前一个写者阻塞也能按时失败。

同批明确 concurrency_safe 的工具与一个 wait 可以并发，无冲突资源由 Registry 协调。
READ_ONLY 可共享读；IDEMPOTENT_WRITE/NON_IDEMPOTENT_WRITE 使用资源写声明；未知范围的写
保守占全局写范围；未声明并发安全的调用保持顺序。资源冲突等待不占 I/O permit。
内置文件工具使用校验后的规范绝对路径，同文件的别名、目录/后代冲突都协调。
普通错误为独立结构化 Tool Result，单工具超时独立处理；用户取消传播到活动批次。
预算耗尽及未知外部效果作为硬停止条件取消批次。结果按 Provider 原 Tool Call ID 顺序补齐。

管理 RPC 使用 max_concurrent_control_calls（默认 1），不被 max_concurrent_tool_calls 普通 I/O
容量饱和阻塞。wait 两种容量均不占。控制 RPC 自身仍有限流，不能无限创建运行中的管理操作。

Ready 队列按优先级、每 2 秒 Aging、correlation 的已派发次数和创建时间排序。
解阻塞前置最多提升一级；同 Session 永远按 Run 顺序执行。完整协议检查点在存在其他合法工作时
让出执行段，让长任务在下一次模型请求前给新交互机会。不能抢占正在进行的 Provider 请求或
副作用工具；即时性受该调用的 timeout/deadline 约束。关闭 priority_scheduling 恢复 FIFO。

可配置 max_active_sessions、max_queued_runs、max_child_sessions_per_session、
max_session_depth、每 Run 层级预算。前两者分别计量未归档 Session 与排队 Run；
max_child_sessions_per_session 计量该 Session 历史创建的子 Session，归档不会重置递归配额。

CLI 在读下一次输入时允许后台任务执行。所有 Task、计时器和 Provider 在上下文退出时关闭。
不支持同一 SQLite 数据库多个 Runtime 的分布式调度；OS 文件锁只负责拒绝此用法。


0.2.1：首次工作单元前不合作让出；以后只向有效优先级不低于自己的 Ready 工作让出。冲突资源请求按到达顺序协调，避免新读者饿死等待写者；独立资源仍可进展。配额等待和 Retry-After/backoff 不占 LLM 许可，预算/配额在实际发送前一起 admission。
