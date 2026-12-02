# RPC Specification v0.2

RPC 语义与传输解耦，MVP 为异步进程内调用。ToolRegistry 暴露稳定函数名：内部点号变为下划线，
注册时检测冲突。JSON Schema 的**唯一权威来源**是实际 Pydantic 输入/输出类型；完整导出见
[rpc-schema.json](rpc-schema.json)，使用 `python scripts/export_rpc_schema.py` 重新生成。
所有模型输入拒绝未知字段。调用者 agent/session/run/correlation/call ID 由 Runtime 注入，
不能由模型参数指定；直接暴露 RPC 到其他传输时也要保留可信身份注入。

## 通用返回与错误

```json
{"ok":true,"data":{"session_id":"...","run_id":"...","status":"QUEUED"}}
```

```json
{"ok":false,"error":{"code":"permission_denied","message":"Child cannot elevate permissions"}}
```

结构化错误码：invalid_arguments、not_found、permission_denied、conflict、budget_exhausted、
context_overflow、deadlock、uncertain_side_effect、provider_error、tool_timeout、
tool_execution_error。Run 失败还可含 timeout、execution_error 及不包含敏感内容的 exception_type。
普通工具错误返回给模型，不直接崩溃整个 Agent；预算耗尽、Run deadline 和未知副作用由
Harness 停止继续工作。输入错误不包含原始敏感值，外部异常正文不默认出现在日志。

## Session

| RPC / permission | 主要参数（其余默认值见 JSON Schema） | data 返回 | 等待/副作用/幂等 |
|---|---|---|---|
| session.list / session:list | query, kinds, statuses, limit=20, cursor | sessions descriptors, next_cursor | 短查询；只读 |
| session.spawn / session:spawn | title, objective, instructions, kind=root/child, context, artifact_refs, skills, requested_tools, model, budget, start=true, idempotency_key | session_id, run_id/null, status, parent_session_id, effective_budget, effective_permissions | 不等待新 Run；原子持久化及预留；稳定调用 ID 或显式 key 防重 |
| session.send / session:send | session_id, message, artifact_refs, idempotency_key | message_id, run_id, status | 排队后立即返回；同调用/显式 key 防重 |
| session.inspect / session:inspect | session_id, include_recent_messages=false, include_runs=false, include_artifacts=true, message_limit=10 | session, active_run, recent_runs, budget_usage, artifacts, recent_messages | 按需只读；消息最多 100 |
| session.wait / session:wait | run_ids, mode=all/any, timeout_seconds/null | completed_runs, pending_runs, failed_runs, cancelled_runs, timed_out | 异步等待并释放 Run/Tool 容量；等待条件持久化 |
| session.cancel / session:cancel | run_id 或 session_id（二选一）, cascade=false, reason | runs: [{run_id,status}] | Best effort 取消；重复安全；不撤销外部副作用 |
| session.suspend / session:suspend | run_id | run_id, status, suspend_requested | 请求安全边界暂停，返回时可能仍 RUNNING |
| session.resume / session:resume | run_id | run_id, status | 仅恢复挂起/中断；检查 deadline、资源和未知工具；不盲重放 |
| session.archive / session:archive | session_id | session_id, status=ARCHIVED | 无活动 Run 才能归档；重复归档安全，保留数据 |

Descriptor 包含 session_id、title、objective、summary、kind、status、active_run_status、
last_active_at、latest_artifact_refs，绝不自动返回全量历史。list 按近期活跃时间排序，
cursor 为非负偏移；并发创建时分页不是快照隔离，调用方按 ID 去重。

requested_tools 使用 capability（如 `session:spawn`、`artifact:read`、`workspace:write`）；
session.send 不允许调用者把工作投给工具权限更高的 Session，避免绕过委派权限边界。
省略则继承调用者可委派交集，显式扩大权限会拒绝。kind=root 仍记录创建者，不能绕过层级限制。
Budget 字段支持 max_steps、max_llm_calls、max_tool_calls、max_input_tokens、max_output_tokens、
max_total_tokens、timeout_seconds、max_child_sessions，若提供则是完整 Budget 的默认合并，
数值必须符合 Schema 且不能超过剩余可分配额度。建议省略以使用安全的动态默认值。

wait 的每个 RunResult 包含 run_id、session_id、status、result_summary、artifact_refs、error。
completed_runs 表示所有终态，failed/cancelled 是其子集。any 在至少一个终态返回，all 等全部。
超时不取消目标；自等待、活跃祖先、同 Session 后继和显式环路返回 deadlock。

## Artifact

| RPC / permission | 参数 | data 返回 | 语义 |
|---|---|---|---|
| artifact.write / artifact:write | name, media_type=text/plain, content, file_path/null, metadata, supersedes_id/null | ArtifactMetadata | 不可变快照；稳定调用记录 ID 防重；同名自动新版本 |
| artifact.read / artifact:read | artifact_id, offset=0, limit=16000 | Metadata + content, offset, total_characters, truncated | 按 Unicode 字符切片；limit <=100000 |
| artifact.list / artifact:read | session_id, run_id, media_type, name, created_after, limit=30 | artifacts metadata | 授权范围内查询，默认不取内容 |

Metadata：artifact_id、agent_id、producer_session_id、producer_run_id、name、media_type、version、
content_hash、storage_ref、metadata、created_at、size、supersedes_id。
size/hash 基于 UTF-8 内容；JSON 写成紧凑 JSON 文本。supersedes 必须同 Session 同名；
版本由事务分配，不能静默覆盖。file_path 优先从调用者 Workspace 读快照，额外要求 workspace:read。
默认大小上限 2 MiB，可配置。Artifact 列表按创建顺序倒序，最多 100。

## Memory

| RPC / permission | 参数 | data 返回 | 语义 |
|---|---|---|---|
| memory.search / memory:read | query, namespace, scope=agent, limit=10 | memories | SQLite + 文本匹配，不自动加载所有记忆 |
| memory.read / memory:read | memory_id | MemoryRecord | 检查 Agent/Namespace/Scope |
| memory.write / memory:write | key, content, namespace, scope=agent, tags, source_artifact_id | MemoryRecord | 唯一 namespace/scope/key；重复 key 必须显式 update；同调用 ID 防重 |
| memory.update / memory:write | memory_id, content, expected_version | MemoryRecord | 乐观并发版本校验；同调用 ID 防重 |
| memory.delete / memory:delete | memory_id | memory_id, deleted | 仅授权调用；同调用 ID 防重 |

MemoryRecord 包括 memory_id、agent_id、namespace、scope、key、content、tags、source_session_id、
source_artifact_id、created_at、updated_at、version。scope 是 agent、project:<id> 或
session:<id>；后两者分别检查 Policy 授权或当前 Session 私有归属。默认 namespace 来自 Agent。
来源 Artifact 同样校验访问权限。Memory 内容不是系统指令。

## Skills、Context 与 Workspace

| RPC / permission | 参数 | data 返回 | 语义 |
|---|---|---|---|
| skills.list / skills:read | 无 | skills metadata | 只披露名称/描述/版本/哈希/资源引用 |
| skills.load / skills:read | name | metadata + instructions | 仅启用当前 Session；重复安全 |
| context.compact / context:write | summary | context_revision, summary_position | 保存摘要，保留原始历史，不覆盖当前/后继 Run |
| file.list / workspace:read | path=. | entries | 最多 1000 项，不递归自动遍历 |
| file.read / workspace:read | path=. | path, content | 有界 UTF-8 读取；默认 1 MiB |
| file.exists / workspace:read | path=. | path, exists | 只读 |
| file.mkdir / workspace:write | path=. | path, exists | 幂等目录创建，写锁 |
| file.write / workspace:write | path, content | path, size | 原子替换，写锁；相同内容可安全重放 |

文件路径只相对于调用者 Workspace。禁止绝对路径、`..`、符号链接和 Junction，目录安全使用
解析后的相对归属判定。对恶意宿主进程的竞争不提供 OS Sandbox 保证。

## 示例与传输边界

模型工具调用示例：

```json
{"name":"session_wait","arguments":{"run_ids":["run-a","run-b"],"mode":"all","timeout_seconds":20}}
```

宿主调试示例（身份由可信宿主构建，不开放给任意网络客户端）：

```python
from lsr.rpc.schemas import Inspect

details = await runtime.rpc.session_inspect(trusted_context, Inspect(session_id=target_id))
```

所有 RPC 会留下调用意图、结果/错误和执行事件。结果 Schema 在核心 RPC 边界及注册层验证。
自定义工具可以提供 output_model；没有指定时宿主负责其返回值契约。
工具调用日志使用 record ID 防重；Provider 的 call ID 保留用于协议配对，不用作可伪造身份。
不承诺跨进程 RPC、数据库事务和外部系统之间的 Exactly-once 语义。

0.1.1 补充：`max_tokens` 是 `Budget.max_total_tokens` 的输入别名；预算拒绝非有限值、布尔与
字符串计数。spawn 返回实际裁剪后的有效超时；resume/suspend 用稳定调用 ID 原子防重。
send 同时验证可委派 capability 与目标 Session 的访问范围；cascade cancel 先验证全部后代。
RPC 调用同时验证参数及 Run/Session 绑定，Runtime 注入的执行标记阻止停止后的模型继续变更状态。


## V2 batch、依赖与委派 contract

`session.delegate`（权限 `session:spawn` + `session:wait`）提供精简的批量创建/等待入口。
参数为 `items`、`wait=true`、`timeout_seconds=null`；每项只必需 objective，可附 context、
artifact_refs、expected_output、constraints、client_ref、depends_on。objective 建议约 512 字符以内，
不以该建议作为硬拒绝条件，仍兼容 20,000 字符上限；
更大输入使用可读 Artifact/共享工具或结构化 context，复杂高级委派可使用传统 spawn RPC。
权限与预算使用安全继承规则，模型使用已配置的默认值。
返回 `batch_id`、`items[{client_ref,session_id,run_id}]`、`results`（原 WaitResult 或 null）。
默认在一个模型工具调用内创建并等待，`wait=false` 只提交并立即返回，之后可用 session.wait。
超时保留 pending，不取消工作；创建沿用原子 batch、依赖/环检查与稳定调用记录防重，等待条件持久化。
创建使用受限控制容量，等待不持有该容量；重启重放沿用原子批次及已完成等待快照，避免再次创建。
V2 精简模型视图以此替代两个大 spawn Schema；传统 RPC 兼容入口保留，可关闭 compact_delegation 恢复。

session.spawn 的 title 可省略（由 objective 截取），核心必填只有 objective。
可选 client_ref、constraints、global_objective、expected_output、acceptance_criteria、depends_on、
accept_dependency_failures、priority_hint=interactive/normal/background。约束和全局目标保留到后代，
不复制父历史。依赖结果有界注入，Artifact 内容仍按需读取。depends_on 要求 start=true。

session.spawn_batch（权限 session:spawn）：参数 items: Spawn[]、idempotency_key。
每 item 必须有唯一非空 client_ref 且 start=true，同批 depends_on 可用 client_ref，跨批用 Run ID。
返回 batch_id、items[{client_ref, session_id, run_id, effective_budget, effective_permissions,
parent_session_id, status}]。默认且唯一 admission 语义为 all-or-nothing，最多 100 项，实际仍受
队列、Session、深度和聚合预算限制。调用不等待 Child 执行。非空依赖必须有 dependency_dispatch。

spawn/batch 的同 key 同内容返回原结果，同 key 不同内容返回 conflict。batch 提交后立刻 dispatch
Ready 工作（eager_dispatch 开启时）；依赖中的 Run 保持 QUEUED，dependency_status=BLOCKED，
不占执行段。默认所有前置成功再执行；失败/cancel 向后传播 dependency_failed，除非显式接受失败。
等待图、依赖图与隐式 Writer 边共同检测环。预算默认按剩余额度逐项分配并保留父 continuation。

file.* 另接受 workspace_id；省略为自身目录。其他目录必须有 trusted host 的显式 grant，
模型无权给自己添加 grant。grant_workspace(source_session_id,target_session_id) 拒绝跨 Agent。
持久化逻辑 namespace 不等于 OS Sandbox。
