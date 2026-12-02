# 实际验证报告

交付日期：2026-11-25（用户时区 Asia/Shanghai）。项目：`D:\LSR`。

## 环境与质量检查

Python 3.12.14，Windows。依赖：pydantic 2.14.4, httpx 0.28.1, pytest 9.2.0, pytest-asyncio 1.5.0, ruff 0.17.6。
可复现的实际安装版本保存于 `requirements-dev.lock.txt`。

- `ruff check .`：通过，见 reports/ruff.txt。
- `ruff format --check .`：通过，见 reports/ruff-format.txt。
- `pytest -q`：**105 passed，0 failed，12.02 秒**，见 reports/pytest.txt。
- `python -m build --no-isolation`：成功生成 wheel 与源码包，见 reports/build.txt。
- wheel 资源检查：包含 3 个 SKILL.md 与初始 SQL Migration；源码包包含 Benchmark Harness。
- 0.1.1 包含 v1→v2 Migration，第二轮逐条审查与修复证据见 [spec-audit.md](spec-audit.md)。
- 独立 wheel 环境：在源码目录之外导入 site-packages 安装并运行完整三子 Session Demo，成功。
- CLI direct/parallel Demo、四个 Python 示例与 CLI 管理命令 smoke 均已实际执行成功。
- 并发示例实际观察到 3 个活动 Run、3 个并发 Mock 请求，见 reports/parallel-example.txt。

测试覆盖正常执行、错误、预算、超时、取消、等待容量、Single Writer、协议配对、权限/Scope、
路径 Traversal/链接、输出 Outbox、QUEUED/INTERRUPTED/WAITING 恢复、已确认工具防重放、
未知非幂等操作挂起及真实子进程 os._exit 硬退出恢复。HTTP Provider 使用 httpx MockTransport
测试请求格式、工具 ID、Usage、重试和缺少密钥的明确错误。

## 实际 Mock Benchmark

命令：`python -m benchmarks.runner --repetitions 3 --delay 0.15 --output reports/mock-benchmark.json`。
共 36 次评分样本，全部成功。下表单位为秒，单元格为 P50 / P95。

| 场景 | Sequential | Multi-session | 成功率 |
|---|---|---|---|
| simple-direct | 0.0891 / 0.0966 | 0.0802 / 0.0851 | 100% / 100% |
| independent-research | 0.7798 / 0.7906 | 0.8701 / 0.8967 | 100% / 100% |
| dependent-multistep | 0.7482 / 0.8314 | 0.7758 / 0.8314 | 100% / 100% |
| context-heavy | 0.8141 / 0.8734 | 0.8521 / 0.8655 | 100% / 100% |
| intent-routing | 0.2996 / 0.3201 | 0.6439 / 0.6501 | 100% / 100% |
| failure-recovery | 0.3521 / 0.3642 | 0.4059 / 0.4652 | 100% / 100% |

最大活动 Run 并发：3。
恢复成功：6/6；
有标注的路由正确：3/3。
全部 sample 的 LLM 次数、Input/Output/Total Tokens、Tool 次数、Session 数、并发、错误、
重试与最终答案均保存在 [JSON](../reports/mock-benchmark.json) 和 [CSV](../reports/mock-benchmark.csv)。

这些是**确定性 Mock 工作负载的实际运行时间**，Token 为启发式估算，不是真实模型性能。
在这组短延迟任务中，额外调用、事务与成果整合可能抵消并发收益；不能宣称全面加速。
每策略每场景仅 3 个样本，P95 取 nearest-rank，统计意义有限。

## 未执行验证与当前限制

用户未提供用于本次验证的真实模型配置/密钥，未执行付费 LLM 调用或 Real Provider Benchmark；
真实模式代码已实现，外部端点兼容性和真实规划质量尚未实测。
当前 Windows 限制沙箱阻断 asyncio 初始化需要的本机 socketpair；异步测试、Demo 和 Benchmark
因此在获准的沙箱外执行。依赖下载也经获准联网完成，缓存/环境均在 D:。

没有实现分布式调度、HTTP/聊天平台 Channel、Vector DB、Terminal 或 OS Sandbox；这些属于
非 MVP 扩展。当前是单进程、应用级权限与 Workspace 边界。未知非幂等副作用需可信操作者核实，
不保证外部 Exactly-once；Outbox 是至少一次交付。Token 估算不等于准确计费硬限制。
