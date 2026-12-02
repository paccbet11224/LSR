# 架构

采用 asyncio + SQLite 的模块化单体。AgentRuntime 负责应用资源；Coordinator 只决定何时
有容量运行，不理解任务含义；ContextBuilder 只装配当前输入；ToolRegistry 校验工具；
RPC 实现系统操作。没有独立认知 Planner、Intent Router 或角色继承树。

## 职责

| LLM 的认知决策 | Harness 的确定性保证 |
|---|---|
| 意图、复用哪个 Session、如何拆解 | 持久化、状态转换、Single Writer |
| 串行还是并行、何时等待 | Worker/LLM/Tool 三种独立并发限制 |
| 什么上下文相关、如何综合 | 上下文上限、工具协议完整性、原始历史保留 |
| 验证方式、是否保存记忆 | 权限、路径、预算、取消、超时、恢复 |

## 执行过程

1. Channel 持久化输入、创建 Run、记录事件。忙碌 Main 的新输入进入 Control Session。
2. Coordinator 获得 Session 单写者所有权和可执行许可。
3. Agent Loop 先处理持久化的未完成工具批次，再构建 Context。
4. 预留当前 LLM 请求 Tokens、计入步骤/请求次数，获得独立 LLM 许可调用 Provider。
5. 同一事务保存 Usage、assistant tool calls 和工具意图；最终输出与 Run 完成事务提交。
6. 按副作用、并发声明和规范化资源读写声明协调工具；无冲突操作并行，结果按原调用顺序提交。
7. 每个安全边界生成 Checkpoint。循环直到最终响应、预算耗尽、取消、超时或挂起。

## 隔离和共享

每个 Session 的消息、摘要、权限、预算、工作目录和状态独立。Run 不持有 Python Task；
客户端、锁和 Task 只在应用对象内。Child 获得同 Agent 身份与显式传递的内容，不复制历史。
同 Agent 默认可共享授权 Artifact 和 Agent Memory；Session 私有 Memory 仅自己可读。
`allowed_session_ids` 可缩窄 Session/Artifact 访问；工具身份始终从 Run/Session 注入。

SQLite 序列化事务完成并发写，文件替换由工具写锁保护。Artifact 以 SQLite 文本为权威内容，
版本、哈希、内容和事件原子提交，避免 DB 与文件两阶段写入的不一致。
Workspace 的独立目录与路径验证只提供应用级边界，不表示已经实现 OS 安全隔离。

## 资源生命周期

`async with AgentRuntime(config)` 获取数据库 OS 锁、打开 WAL SQLite、初始化 Provider、
发现 Skills、加载身份、恢复队列。退出停止接受输入、停止到期计时器、将 RUNNING 标为
INTERRUPTED、取消管理中的 Task、关闭 Provider/DB 并释放文件锁。
数据库事务在后台线程串行执行，绝不跨越 LLM/Tool 的 await；取消时等待事务完成再释放锁。

事件表是事实来源；EventBus 为每个订阅者提供独立唤醒。Channel Outbox 与最终结果在同一
事务中产生，CLI 重启可交付未确认回复，消息具备稳定 Correlation ID。


## V2 增量

原子 spawn_batch 将权限检查、预算预留、创建、依赖边与幂等指纹在一个事务提交；提交后通知
Coordinator，不等待父推理。显式依赖保留为 QUEUED + dependency_status=BLOCKED，无占用许可。
Ready 自动唤醒，失败默认传播；wait/依赖/Single Writer 共用循环检测。

调度器只为当前可用执行容量创建活动 Run，独立控制 LLM、普通 I/O Tool、控制 RPC。
等待释放执行段许可，仍持有 Session 单写者所有权；完整工具批次和推理检查点可合作让出，
让 Interactive/Normal/Background、Aging、关联请求公平性和有限依赖提升产生实际调度作用。

LLM Gateway 为 Runtime 内所有请求共用持久化滑动窗口 RPM/TPM，预留输入估算+输出上限，
以 Provider Usage 结算并记录缓存。重试也经共享配额和预算；未知用量保守保留，不能回收成新额度。
五 Profiles 与独立 Flags 只改变机制；仍没有必经 Planner、Router、Review 或每轮总结。
详见 profiles.md、headless-api.md、tracing.md、v2-validation.md。
