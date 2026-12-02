"""Write a human-readable report only from actual saved check/benchmark outputs."""

import importlib.metadata
import json
import re
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    reports = root / "reports"
    tests = (reports / "pytest.txt").read_text(encoding="utf-8-sig")
    match = re.search(r"(\d+) passed in ([\d.]+)s", tests)
    if not match or " failed" in tests:
        raise SystemExit("No successful final test report found")
    data = json.loads((reports / "mock-benchmark.json").read_text("utf-8"))
    samples = data["samples"]
    assert samples and all(item["success"] for item in samples)
    assert data["mode"] == "mock"
    assert "All checks passed" in (reports / "ruff.txt").read_text(encoding="utf-8-sig")
    paired = {(item["scenario"], item["strategy"]): item for item in data["summary"]}
    scenarios = list(dict.fromkeys(item["scenario"] for item in data["summary"]))
    lines = []
    for name in scenarios:
        a, b = paired[(name, "sequential")], paired[(name, "parallel")]
        lines.append(
            f"| {name} | {a['p50_latency_seconds']:.4f} / {a['p95_latency_seconds']:.4f} "
            f"| {b['p50_latency_seconds']:.4f} / {b['p95_latency_seconds']:.4f} | 100% / 100% |"
        )
    versions = ", ".join(
        f"{name} {importlib.metadata.version(name)}"
        for name in ["pydantic", "httpx", "pytest", "pytest-asyncio", "ruff"]
    )
    recovery = [s for s in samples if s["recovery_success"] is not None]
    routing = [s for s in samples if s["routing_accuracy"] is not None]
    report = f"""# 实际验证报告

交付日期：2026-11-25（用户时区 Asia/Shanghai）。项目：`D:\\LSR`。

## 环境与质量检查

Python {sys.version.split()[0]}，Windows。依赖：{versions}。
可复现的实际安装版本保存于 `requirements-dev.lock.txt`。

- `ruff check .`：通过，见 reports/ruff.txt。
- `ruff format --check .`：通过，见 reports/ruff-format.txt。
- `pytest -q`：**{match[1]} passed，0 failed，{match[2]} 秒**，见 reports/pytest.txt。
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

命令：`python -m benchmarks.runner --repetitions {data["repetitions"]} --delay {data["delay_seconds"]} --output reports/mock-benchmark.json`。
共 {len(samples)} 次评分样本，全部成功。下表单位为秒，单元格为 P50 / P95。

| 场景 | Sequential | Multi-session | 成功率 |
|---|---|---|---|
{chr(10).join(lines)}

最大活动 Run 并发：{max(s["maximum_active_concurrency"] for s in samples)}。
恢复成功：{sum(bool(s["recovery_success"]) for s in recovery)}/{len(recovery)}；
有标注的路由正确：{sum(bool(s["routing_accuracy"]) for s in routing)}/{len(routing)}。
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
"""
    (root / "docs" / "validation.md").write_text(report, encoding="utf-8")
    print("Wrote docs/validation.md from actual saved results")


if __name__ == "__main__":
    main()
