# Context Management

ContextBuilder 注入 Agent 指令、Runtime 硬边界、Session 指令/目标、Skills 元数据与已加载正文，
然后添加显式 Session 数据、已有摘要、相关近期历史、当前输入与完整工具交互组。
工具定义按真实权限筛选，计入上下文估算，并预留输出 Tokens。

历史按逻辑 Run 顺序分组，忽略当前 Run 之后的排队输入。裁剪按从旧到新的完整 Run/工具组
进行，保留当前输入和最新完整 assistant/tool-call/results 组，不出现孤立 tool result。
必要指令、当前输入、最新组或工具 Schema 超出上限时返回 context_overflow，不截断约束。
Token 估算为 UTF-8 字节长度启发式，不是模型专用 Tokenizer。

memory.search/read、artifact.read 的结果是显式工具数据，才进入后续推理。Artifact 引用默认
只注入 ID。不会自动读其他 Session 历史、全部 Memory 或全部 Artifact，不复制父推理记录。
Memory 和外部资料不能授予权限或覆盖系统指令；真正权限由工具层保证。

context.compact 接收模型/宿主明确提供的 summary，保存覆盖的历史位置及 context_revision，
只覆盖之前 Run 的历史；不覆盖当前或未来排队输入。原始消息始终保留，可通过 inspect 查询。
不为 Compaction 强制额外 LLM 调用，也不自动判定语义相关性。超大工具输出应写 Artifact
再分页读取。Skills 默认只披露元数据，可通过 skills.load 加载正文。

第二轮修复后，摘要还记录 `summary_run_id`，按逻辑 Run 边界过滤历史，避免旧 Run 的晚到消息
位置覆盖已经排队的新输入。失败/取消历史中的不完整工具协议组只从推理视图过滤，原记录不删。
必要上下文优先于可选 Skills 目录信息和旧摘要；运行元数据包含当前 Run/Session ID 与剩余预算。
现在也提供执行容量、活动执行段、委派工具/深度/创建数量上界、剩余时间、输出上界及原生工作区范围。
这些是事实快照，不代替 admission 检查，不泄露其他 Session 历史，不由程序替模型决定拆分。
主动委派策略和真实模型验证方式见 [主动委派说明](autonomous-delegation.md)。

V2 的精简委派视图保留全量权限检查，但用更短的 delegate Schema 代替模型上下文中的 spawn/batch。
达到委派深度限制的子任务默认只获得简短执行指导；显式加载的 Skill 不被删除。
`runtime.final_output_format=json_object` 是显式最终输出契约，不根据任务关键词推断，不影响原生 tool_calls。
交付结果规范化为纯 JSON，消息历史保留原始模型回答，事件记录校验/规范化是否发生；失败计入真实 Usage。

