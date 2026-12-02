# Benchmark Harness

```powershell
python -m benchmarks.runner --repetitions 3 --delay 0.15 --output reports/mock-benchmark.json
python -m benchmarks.runner --scenarios independent-research context-heavy --repetitions 5 --delay 0.5
# 需要用户自己的模型配置、API Key，会产生费用
python -m benchmarks.runner --real --config config.toml --repetitions 1 --output reports/real-benchmark.json
```

Mock 是可重复决策序列 + 确定性 I/O 延迟。Sequential 与 Parallel 采用相同 Mock 模型、工作工具、
数据和总资源约束。Sequential 只有一个工作 Session，且移除 spawn/send/wait 权限；Parallel
允许模型按脚本决定委派，不在 Runtime 内硬编码工作流。强依赖步骤在两种策略下都顺序执行。
工具为无副作用的整数平方夹具，独立任务用相同三个输入，答案由代码评分。

场景与固定评分规则：

| 场景 | 任务 | 正确结果 |
|---|---|---|
| simple-direct | 2+2，无工具 | 4 |
| independent-research | 1、2、3 的平方整合 | 14 |
| dependent-multistep | 从 x=1 顺序执行 x=(min(10,x+1))² 三次 | 100 |
| context-heavy | 同样三个平方、每个结果带 2000 字符证据 | 14 |
| intent-routing | 继续一个已存在的工作空间（Parallel）或单 Session 对应工作 | 4，另检查 send 目标 ID |
| failure-recovery | 工具开始后关闭 Runtime，再恢复执行 | 4，检查恢复成功 |

路由场景在 Parallel 预置一个空闲已有 Session，额外创建开销计入时间；Sequential 直接在
自身执行相同计算。它验证明确标注的任务复用行为，不能代表自然语言意图理解的总体准确率。
恢复场景用真实 SQLite、真实关闭/重开和工具重放，不是预设的 recovery_success=true；
它模拟执行中断，另有自动化测试使用真实子进程 os._exit 验证硬退出恢复。

真实模式使用配置的 OpenAI-compatible Provider，**不调用 scripted responder**，由模型读取
自然语言任务并选择工具。真实模式的成本、路由正确率与答案可能失败，所有失败如实评分。
它需要外部服务；当前未提供 API Key，未做真实测量。

输出同名 JSON 和 CSV。每个 sample 包含实际最终结果、错误、成功、端到端秒数、逻辑 LLM 次数、
输入/输出/总 Tokens、估算标记、Tool 次数、Session 数、最大活动 Run 并发、失败率、Provider
重试次数、恢复成功与路由准确率（不适用则 null）。summary 按场景/策略输出成功率与 P50/P95。
P50/P95 使用 nearest-rank；少量样本并非稳定性能估计。LLM Calls 是逻辑请求数，HTTP 重试
另行记录。Token 可能来自 Provider Usage，也可能是明确标记的估算。

计时包括 Runtime 启动、任务创建与结果获得；工具延迟由 --delay 决定。文件系统、SQLite fsync、
更多 LLM 往返和结果整合都造成真实开销，短任务不保证加速。不要挑选有利样本宣称模型性能。
Mock 只能验证执行与并发机制；模型规划质量、真实研究成功率和价格必须另行实验。

0.1.1 保留用户配置的执行预算，不再隐式增加步骤数；恢复场景竞速监测工具边界与 Run 结束。
如果模型未调用恢复工作工具、提前失败或超时，记录 recovery_not_exercised 和失败评分，
不会一直等待已经不可能发生的事件，也不会把只答对固定数字当作成功恢复。

