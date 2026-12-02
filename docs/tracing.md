# Execution tracing

SQLite events 为事实来源，`task_api.export` 输出任务范围 JSONL。事件含 Agent、Session、Run、
Correlation、墙钟时间、单调时间、Process ID、Parent Run ID；工具事件含 Call ID；依赖就绪
事件含 Dependency IDs。请求正文、原始外部异常、密钥不自动写入事件。
跨重启按序号与墙钟恢复关系；同进程耗时以单调时钟为准。

```powershell
python -m lsr.tracing reports/task-trace.jsonl
```

输出包含委派与依赖关系、Run 执行区间、真实 I/O handler 区间、并发峰值、队列等待、限流等待、
显式等待、LLM 次数、协调 RPC 累积耗时，以及 observed critical path 的事件序列。
关键路径在记录事件因果图上重建：同 Run 先后、父创建子、依赖完成、wait 解锁。
并发分支在 join 取最大值，避免把 Parent 等待与 Child 执行时间重复相加。
它描述本次观察，不表示理论最优、未来耗时预测或完整的外部服务内部因果。

`run_busy_union_seconds`/`tool_busy_union_seconds` 合并重叠区间，表示墙钟覆盖；
`run_slot_seconds` 累加各槽占用，表示总资源使用。传入容量时计算利用率。
wait 不记为 I/O permit 使用，Session RPC 另受 control capacity 限制。
协调耗时为非 wait Session RPC 累积时间，不能与嵌套区间相加解释为总延迟。
不完整事件与跨进程墙钟偏移限制分析精度；不宣称分布式跟踪保证。

0.2.1：执行区间按同进程单调时间归一化，Run 完成、队列和等待耗时也使用单调计量；跨进程回退到墙钟。llm_round_trips 包含重试，llm_inference_rounds 表示模型推理轮数，两个量不混用。
