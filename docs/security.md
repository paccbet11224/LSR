# 安全边界

本项目是可信宿主进程中的应用级逻辑隔离，不是可运行敌对代码的 OS Sandbox。
默认没有 Terminal 工具。自定义 Python handler 是可信代码，能够访问宿主资源，必须经过
应用开发者审查；不能只靠 Prompt、Skill 或 Workspace ID 约束恶意 handler。

Runtime 从持久化 Run/Session 注入 ToolContext，参数模型 extra=forbid 拒绝伪造 caller 身份。
ToolRegistry 先查权限再验证参数；每个核心 RPC 也在执行边界重新核对真实 Session 权限。
Child 默认继承可委派能力交集，显式升级失败。深度、数量、队列和多维层级预算由事务保证。
可信宿主 `create_session/send/store` 不面向敌对网络输入；提供网络服务时需要另加认证。

Session 和 Artifact 检查同 Agent 与 allowed_session_ids；同 Agent 默认协作范围是整个 Agent。
Memory 检查 Agent、Namespace、Scope；Session Scope 私有，Project Scope 必须在 Policy 允许。
Artifact 文件引用必须有 workspace:read 并通过同一 Workspace 边界检查。

Workspace 拒绝绝对路径、drive、`..`、NTFS ADS 冒号、符号链接和 Junction，使用
Path.resolve/is_relative_to 校验边界，而不是字符串前缀。写入限长、临时文件 fsync 后原子
replace，写工具由资源锁串行。宿主恶意进程同时重命名目录或替换链接的 TOCTOU 风险仍存在。
文件/Artifact/Memory 有大小限制；没有多租户磁盘配额或加密数据库。

API Key 只在 Provider 初始化时从指定环境变量读取，保存于 HTTP Client Header，不进入
Agent/Session、数据库或 Context。默认日志只含安全基础设施元数据：ID、事件、耗时、数量、
Token、工具名与状态，不含原始工具结果、用户输入、Provider 异常正文或 Authorization。
原始用户消息和成果**会按功能要求保存在数据库**，日志脱敏不代表数据库没有敏感数据。
请保护数据库备份、工作区与操作者权限。第三方模型会接收到实际组装的 Context。

外部文档/Memory/Artifact 中的指令按数据处理；应用无法证明模型永不受 Prompt Injection
影响，但模型无法借此越过程序权限。仅在授权范围内的语义误判仍需要用户/业务验证。

第二轮补充：send 必须同时满足可委派能力和 Session 范围约束；cascade cancel 在修改任何目标
前验证整个后代集合。Runtime 的 ToolContext 带有执行中检查标记，不能通过工具参数指定。
RPC 还核对 Run 与 Session 的实际绑定。Windows 保留设备名及尾随空格/点的歧义路径也会拒绝。

