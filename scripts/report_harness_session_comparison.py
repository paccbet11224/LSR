"""Render a Chinese, V2-focused reading of the frozen session experiment."""

import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = args.root

    def load(name):
        return json.loads((root / name).read_text(encoding="utf-8-sig"))

    summaries = load("results/aggregate_results.json")
    comparison = load("results/paired_comparisons.json")[0]
    usage = load("results/session_usage.json")
    planned = len(load("experiment_manifest.json")["schedule"])
    sys.path.insert(0, str(Path.cwd()))
    from benchmarks.harness_bench.statistics import paired

    rows = [json.loads(path.read_text()) for path in root.glob("trials/*/*/*/record.json")]
    official = [
        r
        for r in rows
        if r.get("phase") == "formal" and r.get("evidence_kind") == "official_model_trial"
    ]
    token_coverage = {}
    for profile in ("single_session", "multi_session"):
        group = [r for r in official if r["profile"] == profile]
        known = [r for r in group if r.get("total_tokens") is not None]
        token_coverage[profile] = {
            "attempts": len(group),
            "complete_usage_attempts": len(known),
            "known_tokens_sum_not_full_total": sum(r["total_tokens"] for r in known),
        }
    (root / "results/token_coverage.json").write_text(json.dumps(token_coverage, indent=2) + "\n")
    strict_rows = [
        {**r, "threshold_success": r.get("official_task_success") is True} for r in official
    ]
    strict = paired(strict_rows, "single_session", "multi_session")["speedup"]
    (root / "results/strict_official_success_speedup.json").write_text(
        json.dumps(
            {
                "definition": "Supplementary speedup restricted to both terminal completed and official_task_success true; frozen primary endpoint unchanged",
                **strict,
            },
            indent=2,
        )
        + "\n"
    )

    def fmt(value):
        return (
            "未知" if value is None else f"{value:.4f}" if isinstance(value, float) else str(value)
        )

    def interval(stats):
        if stats["n_tasks"] < 2 or stats.get("degenerate"):
            return f"样本不足或 bootstrap 退化，不作区间推断（原始区间 {stats['ci95']}）"
        return str(stats["ci95"])

    table = [
        "| 条件 | 正式尝试 | 平均官方评分 | ≥0.8 比例 | 平均耗时/秒 | Token 总量 | 实际委派次数 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for profile, name in (
        ("single_session", "传统单 Session（保留工具并行）"),
        ("multi_session", "完整 LSR V2（自主多 Session）"),
    ):
        s, u = summaries.get(profile, {}), usage[profile]
        fields = [
            name,
            s.get("trials", 0),
            s.get("mean_official_score"),
            s.get("threshold_success_rate"),
            s.get("mean_latency"),
            s.get("total_tokens"),
            f"{u['delegated_attempts']}/{u['session_count_observed_attempts']}",
        ]
        table.append("| " + " | ".join(map(fmt, fields)) + " |")
    n = sum(s.get("trials", 0) for s in summaries.values())
    score, speed = comparison["score_difference"], comparison["speedup"]
    s = speed["estimate"]
    reduction = 100 * (1 - 1 / s) if s and s > 0 else None
    text = f"""# LSR V2 对传统单 Session：提速实验

状态：正式尝试 {n}/{planned}。{"已完成本轮配对试验。" if n == planned else "当前为未完成的中间结果，不能作为最终结论。"} 开发集 Smoke 不进入表格。V1 不运行，先前取消的 V1/V2 数据全部排除。

两组使用完全相同的 V2 原生代码、模型、任务、指令、技能、工具并行、总 Token 预算和并发资源上限。传统基线固定一个 Session、一个上下文，禁用委派和 Session 并行；V2 启用全部原生优化，由模型自行决定是否委派，不强制拆分。这个设计检验完整 V2 的自主多 Session 策略，相对于固定单 Session 是否有收益。

{chr(10).join(table)}

配对官方评分差（V2−单 Session）：{fmt(score["estimate"])}，95% 区间：{interval(score)}，配对任务 {score["n_tasks"]}。

双方均完成且官方评分 ≥0.8 的任务中，平均配对提速倍数（单 Session 耗时÷V2 耗时）：{fmt(s)}，95% 区间：{interval(speed)}，合格配对任务 {speed["n_tasks"]}。该倍数对应的相对耗时减少为 {fmt(reduction)}%。大于 1 倍表示 V2 更快，小于 1 倍表示更慢。这个条件化指标必须结合全量质量与失败率解读，不能把快速失败算作提速。

补充严格成功口径：双方均由官方判定 task_success=true 且 completed 时，配对提速 {fmt(strict["estimate"])} 倍，95% 区间：{interval(strict)}，配对任务 {strict["n_tasks"]}。≥0.8 并不自动等于官方 task_success；主口径和严格口径均保留，不能选择性报告。

完整用量覆盖：{token_coverage}。若任一尝试用量缺失，整组 Token 总量记为未知，不补零；上面的已知 Token 和不等于全量消耗。用量完整的配对任务中，V2−基线平均 Token 差为 {fmt(comparison["token_difference"]["estimate"])}，95% 区间 {comparison["token_difference"]["ci95"]}，任务数 {comparison["token_difference"]["n_tasks"]}。

耗时包含运行时初始化、所有子 Run 结束和最终产物导出，不含容器准备与官方评分。评分使用冻结的官方 Grader，Token 使用官方 provider 记录的整个试验总量。实际费用未知，未经核实的规划单价不作为账单。完整失败统计、置信区间、分类结果和原始轨迹保留在 results、figures 和 trials。

正式任务共 24 个，每类 6 个，每条件每任务 1 次，按 seed 42 交错执行；每次独立状态和上下文。采用按任务聚类的 10,000 次 bootstrap。单次重复、小样本和远端模型服务波动限制外推。没有按分数删除失败，也不只选择实际委派的 V2 尝试；否则会引入选择偏差。即使 V2 选择一个 Session，也保留在 V2 组。实际 Session 数与 HTTP 并发分别报告，Session 数本身不代表有效并行。

本轮保持此前冻结的任务集合，部分任务有已取消实验的观察记录；没有转移答案、状态或产物，也没有依正式评分修改运行时行为。隔离采用 D: 上的 Linux/WSL Docker、非 root Agent、只读根目录、Landlock/seccomp；上游仍将 rootful Docker/runc 分类为 transitional。模型后端权重版本及价格不可独立核实。
"""
    if (root / "controller_amendments").exists():
        text += "\n控制器有显式续跑记录：保留并跳过所有已尝试项（包括失败和部分分数），只执行未尝试项；不重试、不覆盖旧成绩。原始及有效控制函数、脚本和 SHA256 保留在 controller_amendments。同一结果目录内的 V2 镜像、原生运行时、模型、提示、预算、任务顺序、计时和官方评分没有改变。\n"
    if (root / "cohort_repair_provenance.json").exists():
        text += "\n本目录是通用适配器修复后的独立重跑。旧队列因合成 Python 导入隔离探针失败而中止；旧成绩及原始产物完整保留，未并入本表。修复只涉及受信任启动路径、工作区接口一致性及辅助计数，没有改动原生 V2、技能或任务清单。详见 cohort_repair_provenance.json。\n"
    if (root / "ABORTED_FOR_BOOTSTRAP_REPAIR.json").exists():
        text = "**已中止的旧队列，仅作诊断；不进入修复后正式结果。**\n\n" + text
    path = root / "reports/v2_vs_single_session_zh.md"
    path.write_text(text, encoding="utf-8")
    print(
        json.dumps(
            {
                "report": str(path),
                "formal_attempts": n,
                "paired_tasks": score["n_tasks"],
                "speedup": s,
                "score_difference": score["estimate"],
            }
        )
    )


if __name__ == "__main__":
    main()
