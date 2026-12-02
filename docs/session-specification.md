# Session 与 Run

数据模型定义于 `src/lsr/models.py`，输入与结果 Schema 导出到 `rpc-schema.json`。
Agent 持久存在，Session 保存目标/指令/摘要/权限/工作区/预算和上下文版本；Run 保存一次
输入、独立 ID、模型、预算、Usage、起止/截止时间、Checkpoint、结果 Artifact 与错误。

## 生命周期

Session：ACTIVE、SUSPENDED、ARCHIVED。ACTIVE 可以是空闲；Run 成功后仍可继续同一 Session。

Run 的合法转换：

```text
QUEUED -> RUNNING | CANCELLED | FAILED
RUNNING -> WAITING | SUSPENDED | SUCCEEDED | FAILED | CANCELLED | INTERRUPTED
WAITING -> QUEUED | CANCELLED | FAILED
SUSPENDED -> QUEUED | CANCELLED
INTERRUPTED -> QUEUED | SUSPENDED | CANCELLED
```

状态只能通过统一 transition() 验证，更新与状态事件在同一事务内完成。
WAITING 唤醒后先 QUEUED，再获得许可转 RUNNING。终态不重新进入执行。

## 父子与权限

Main/Root/Child/Control 是逻辑职责，使用同一循环。模型创建的 Root 也记录创建来源的
parent_session_id，避免以修改 kind 绕过深度与资源限制。Child 默认获得可委派权限的交集；
显式 requested_tools 接受权限 capability 名称（如 `workspace:read`），不接受伪造身份。
可选 Agent Policy：`delegable_permissions`、`allowed_models`、`memory_namespaces`、
`project_scopes`，只由可信配置/宿主修改。

## Single Writer 和输入队列

每个 Session 只有一个当前写入 Run，后续输入先持久化成 QUEUED Run。当前写者 WAITING 或
SUSPENDED 时，后续 Run 不抢占历史。Context 根据 Run 创建顺序过滤未来输入，并把属于
同一 Run 的消息恢复为完整顺序，避免“后续输入先入库”导致协议交错。
Channel 的新请求可以用独立 Control Session 响应，不破坏原 Session 所有权。

## 预算

每 Run 有 steps、LLM calls、tool calls、输入/输出/总 Tokens、子 Session 数和超时限制。
创建 Child Run 时在同一事务中为所有计数维度预留额度，Child 再委派也只能花自己的配额。
默认分配剩余额度的一半，为调用者后续整合保留预算；指定更大预算会被拒绝。
子孙数量也从祖先资源树预留，不能用递归绕过父预算。
子树全部终态后按实际 Usage 结算；仍有活动子孙时保留其预留上限。
截止时间不超过资助它的调用者截止时间。外部可信 Channel 的新用户请求获得新 Run 预算。

API 请求前的 Token 估算、请求输出预留和返回后 Usage 分开记录。丢失响应按估算输入加
输出 cap 保守计入。它们不是准确货币计费上限。

## 等待、暂停、取消和恢复

wait 使用明确 Run IDs，支持 all/any/timeout。超时返回 pending 列表，不取消目标。
拒绝自身、当前 Session 队列后继、活跃祖先及 Wait-for Graph 循环。
等待条件与 WAITING 状态原子保存，释放执行许可而保留 Session 单写者所有权。

suspend 返回“已请求”，到工具批次完成/Checkpoint 边界才真正 SUSPENDED。已在最终回答
完成边界自然结束的 Run 可直接成功。暂停不会冻结截止时间；过期时 resume 会明确拒绝。
cancel 支持排队、运行、等待、暂停/中断及级联子树，重复取消安全；不撤销外部副作用。
archive 要求没有非终态 Run，保留全部数据。

启动时恢复 QUEUED，RUNNING 转 INTERRUPTED 后安全重排，WAITING 重建等待条件；
SUSPENDED 不自动恢复。未知非幂等操作需宿主确认，详情见 recovery.md。

父 Run 结束时附带 `child_runs` 的状态快照，不会把仍活动的子任务自动置为成功；后续状态通过
inspect/wait 查询。暂停期间可以继续入队，取消已暂停的头 Run 后重新激活 Session。
Channel 按 channel_id/conversation_id 选择 Main；忙碌时的 Control 只获得有界描述符与相关请求预览。

