"""Analyze autonomous delegation, timing and factual quality without more model calls."""

import argparse
import hashlib
import json
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def evidence(row):
    from benchmarks.real_cases import audit
    from benchmarks.real_grade import factual_grade

    directory = Path(row["result_file"]).parent
    result = load(directory / "result.json")
    facts = factual_grade(row["scenario"], row["result"], load(directory / "inputs.json"))
    raw = factual_grade(
        row["scenario"], row.get("raw_result", row["result"]), load(directory / "inputs.json")
    )
    root = next(r for r in result["runs"] if r["id"] == result["root_run_id"])
    children = [r for r in result["runs"] if r["id"] != root["id"]]
    inputs = load(directory / "inputs.json")
    child_quality = []
    for child in children:
        try:
            value = json.loads(child["result"])
        except (ValueError, TypeError):
            value = None
        case_id = value.get("case_id") if isinstance(value, dict) else None
        correct = None
        if isinstance(case_id, str) and case_id in {"north", "central", "south"}:
            expected = audit(inputs[case_id]["events"], case_id)
            correct = all(
                value.get(key) == wanted
                and (type(value.get(key)) is int if type(wanted) is int else True)
                for key, wanted in expected.items()
            )
        child_quality.append(
            {
                "run_id": child["id"],
                "session_id": child["session_id"],
                "status": child["status"],
                "case_id": case_id,
                "case_facts_correct": correct,
                "llm_calls": child["usage"]["llm_calls"],
            }
        )
    with sqlite3.connect(
        (directory / "state.sqlite3").resolve().as_uri() + "?mode=ro", uri=True
    ) as db:
        calls = db.execute(
            "SELECT name,status,result,started_at,arguments FROM tool_calls"
        ).fetchall()
    spawns = [
        c
        for c in calls
        if c[0]
        in {
            "session_spawn",
            "session.spawn",
            "session_spawn_batch",
            "session.spawn_batch",
            "session_delegate",
            "session.delegate",
        }
    ]
    errors = []
    for name, status, value, _, _ in calls:
        value = json.loads(value) if value else {}
        if status != "COMPLETED" or value.get("ok") is False:
            errors.append(
                {"tool": name, "status": status, "code": value.get("error", {}).get("code")}
            )
    return {
        "sample_id": row["sample_id"],
        "scenario": row["scenario"],
        "profile": row["profile"],
        "repeat": row["repeat"],
        "seconds": row["latency_seconds"],
        "task_success": row["task_success"],
        "execution_succeeded": row["execution_succeeded"],
        "factual_quality": facts["score"],
        "facts_correct": facts["correct"],
        "format_accepted": facts.get("accepted_format", False),
        "strict_json": facts["strict_json"],
        "raw_format_accepted": raw.get("accepted_format", False),
        "raw_strict_json": raw["strict_json"],
        "raw_facts_correct": raw["correct"],
        "output_normalized": row.get("raw_result", row["result"]) != row["result"],
        "child_sessions": len(
            {r["session_id"] for r in children if r["session_id"] != root["session_id"]}
        ),
        "child_quality": child_quality,
        "children_with_model_calls": sum(r["usage"]["llm_calls"] > 0 for r in children),
        "children_succeeded": sum(r["status"] == "SUCCEEDED" for r in children),
        "spawn_attempts": len(spawns),
        "handoff_recorded_argument_bytes": sum(len(c[4].encode("utf-8")) for c in spawns),
        "first_spawn_after_run_start_seconds": min(
            (max(0, c[3] - root["started_at"]) for c in spawns if c[3] is not None), default=None
        ),
        "http_calls": row["http_calls"],
        "http_peak": row["observed_llm_peak"],
        "input_reads": row.get("input_reads", []),
        "tool_errors": errors,
        "run_errors": row.get("run_errors", []),
        "cohort_budget_limited": any(
            err
            and err.get("code") == "budget_exhausted"
            and "cohort" in err.get("message", "").lower()
            for err in row.get("run_errors", [])
        ),
        "local_coordination_seconds": row.get("analysis", {}).get("coordination_seconds"),
    }


def analyze(directory):
    report, plan = load(directory / "report.json"), load(directory / "plan.json")
    snapshot = Path(plan["snapshot"])
    assert all(
        hashlib.sha256((snapshot / name).read_bytes()).hexdigest() == digest
        for name, digest in plan["files_sha256"].items()
    ), "Frozen source has changed"
    assert len(report["meter"]) <= plan["max_http_calls"]
    assert report["accounted_tokens"] <= plan["max_accounted_tokens"]
    assert (
        hashlib.sha256(Path("benchmarks/real_cases.py").read_bytes()).hexdigest()
        == report["cases_sha256"]
    ), "Offline oracle source differs from frozen fixture"
    rows = [evidence(row) for row in report["samples"]]
    for row in rows:
        original = next(s for s in report["samples"] if s["sample_id"] == row["sample_id"])
        root_id = load(Path(original["result_file"]))["root_run_id"]
        requests = [r for r in report["meter"] if r["sample_id"] == row["sample_id"]]
        parent_requests = [r for r in requests if r["run_id"] == root_id]
        row["parent_http_calls"] = len(parent_requests)
        row["parent_http_seconds_sum"] = sum(r["duration"] or 0 for r in parent_requests)
        row["all_http_seconds_sum"] = sum(r["duration"] or 0 for r in requests)
        row["known_provider_tokens"] = sum(r["actual_tokens"] or 0 for r in requests)
        row["provider_usage_complete"] = all(r["actual_tokens"] is not None for r in requests)
        for child in row["child_quality"]:
            child["actual_http_calls"] = sum(r["run_id"] == child["run_id"] for r in requests)
    pairing, pairs = [], []
    for scenario in plan["scenarios"]:
        for repeat in range(plan["repetitions"]):
            selected = {
                r["profile"]: r
                for r in report["samples"]
                if r["scenario"] == scenario and r["repeat"] == repeat
            }
            if set(selected) != {"single_session", "multi_session"}:
                continue
            a, b = selected["single_session"], selected["multi_session"]
            configs = [load(Path(r["result_file"]).parent / "config.json") for r in [a, b]]
            flags = [c.pop("feature_flags") for c in configs]
            valid = (
                a["prompt_sha256"] == b["prompt_sha256"]
                and a["input_sha256"] == b["input_sha256"]
                and configs[0] == configs[1]
                and flags == [{"delegation": False, "parallel_sessions": False}, {}]
            )
            pairing.append({"scenario": scenario, "repeat": repeat, "valid": valid})
            assert valid, "Pairing/configuration integrity failed"
            ea, eb = [next(r for r in rows if r["sample_id"] == x["sample_id"]) for x in [a, b]]
            pairs.append(
                {
                    "scenario": scenario,
                    "repeat": repeat,
                    "single_over_v2_seconds": ea["seconds"] / eb["seconds"],
                    "both_full_success": ea["task_success"] and eb["task_success"],
                    "both_executed_and_facts_correct": all(
                        r["execution_succeeded"] and r["facts_correct"] for r in [ea, eb]
                    ),
                    "valid_speed_comparison": ea["task_success"]
                    and eb["task_success"]
                    and not any(r["cohort_budget_limited"] for r in [ea, eb]),
                    "quality_comparison_evaluable": not any(
                        r["cohort_budget_limited"] for r in [ea, eb]
                    ),
                    "v2_minus_single_factual_quality": eb["factual_quality"]
                    - ea["factual_quality"],
                }
            )
    groups = []
    for scenario in plan["scenarios"]:
        for profile in plan["profiles"]:
            chosen = [r for r in rows if r["scenario"] == scenario and r["profile"] == profile]
            if not chosen:
                continue
            groups.append(
                {
                    "scenario": scenario,
                    "profile": profile,
                    "n": len(chosen),
                    "delegated_tasks": sum(r["child_sessions"] > 0 for r in chosen),
                    "median_seconds": statistics.median(r["seconds"] for r in chosen),
                    "mean_factual_quality": statistics.mean(r["factual_quality"] for r in chosen),
                    "fully_correct_factual_outputs": sum(r["facts_correct"] for r in chosen),
                    "full_successes": sum(r["task_success"] for r in chosen),
                    "accepted_formats": sum(r["format_accepted"] for r in chosen),
                    "raw_accepted_formats": sum(r["raw_format_accepted"] for r in chosen),
                    "raw_strict_json_outputs": sum(r["raw_strict_json"] for r in chosen),
                    "http_peak": max(r["http_peak"] for r in chosen),
                    "known_provider_tokens": sum(r["known_provider_tokens"] for r in chosen),
                    "provider_usage_complete": all(r["provider_usage_complete"] for r in chosen),
                    "budget_limited_tasks": sum(r["cohort_budget_limited"] for r in chosen),
                }
            )
    meter = report["meter"]
    result = {
        "completed_samples": len(rows),
        "planned_samples": plan["planned_samples"],
        "source_integrity_passed": True,
        "pairing_integrity": pairing,
        "model": report["model"],
        "provider_host": report["provider_host"],
        "http_calls": len(meter),
        "accounted_tokens": report["accounted_tokens"],
        "actual_tokens_complete": all(r["actual_tokens"] is not None for r in meter),
        "known_actual_tokens": sum(r["actual_tokens"] or 0 for r in meter),
        "http_statuses": dict(Counter(str(r["status_code"]) for r in meter)),
        "served_models": dict(Counter(str(r.get("served_model")) for r in meter)),
        "grader_sha256": hashlib.sha256(Path("benchmarks/real_grade.py").read_bytes()).hexdigest(),
        "groups": groups,
        "pairs": pairs,
        "samples": rows,
        "cohort_cap_reached": report.get("cap_reached", False),
        "budget_limited_samples": [r["sample_id"] for r in rows if r["cohort_budget_limited"]],
    }
    (directory / "analysis.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    labels = {"single_session": "单 Session", "multi_session": "完整 V2"}
    lines = [
        "# 单 Session 与完整 V2：真实模型开发测试",
        "",
        f"日期：2026-12-02（Asia/Shanghai）。模型：`{report['model']}`；接口：`{report['provider_host']}`。",
        f"已记录 {len(rows)}/{plan['planned_samples']} 个样本尝试，实际 HTTP 请求 {len(meter)}/{plan['max_http_calls']}，保守记账 Token {report['accounted_tokens']:,}/{plan['max_accounted_tokens']:,}。",
        "同一冻结 V2 源码、模型、指令、技能、业务工具和总预算；单 Session 组只关闭委派与 Session 并行，保留工具并行。",
        f"这是当前完整 V2 相对单 Session 的对照，不是提示修改前后的因果实验。本阶段 {plan['repetitions']} 轮；多轮时按 AB/BA 交替，每对使用相同输入和任务。",
        "简单题是整数计算，自主题是三个独立输入的销售审计；自主题不要求创建 Session，也没有人工工具延迟。",
        "",
        "## 自主委派与实际并发",
        "",
        "| 场景 | 条件 | 委派任务数 | HTTP 并发峰值 |",
        "|---|---|---:|---:|",
    ]
    if result["budget_limited_samples"]:
        lines[1:1] = [
            "",
            "**本阶段发生了整轮请求/Token 预算截断。被截断样本的零分和耗时不能用于推断模型事实质量或成功提速；完整成功判定仍保留失败。**",
        ]
    lines += [
        f"| {g['scenario']} | {labels[g['profile']]} | {g['delegated_tasks']}/{g['n']} | {g['http_peak']} |"
        for g in groups
    ]
    lines += [
        "",
        "HTTP 重叠证明客户端请求在途重叠，不独立证明远端 GPU 执行方式。子任务执行、首次委派时机和工具错误保存在 analysis.json。",
        "",
        "## 耗时与结果质量",
        "",
        "| 场景 | 条件 | 中位秒数 | 事实字段平均分 | 事实全对 | 格式通过 | 完整成功 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for g in groups:
        grade = (
            "不可评估（预算截断）"
            if g["budget_limited_tasks"]
            else f"{g['mean_factual_quality']:.1%}"
        )
        lines.append(
            f"| {g['scenario']} | {labels[g['profile']]} | {g['median_seconds']:.2f} | {grade} | {g['fully_correct_factual_outputs']}/{g['n']} | {g['accepted_formats']}/{g['n']} | {g['full_successes']}/{g['n']} |"
        )
    lines += [
        "",
        "完整成功要求整个任务范围执行成功、答案正确、必需输入已读取，且交付输出符合 JSON 协议。事实重评分只对唯一可提取 JSON 独立评分，不覆盖原始评分记录。",
        "本轮启用显式 JSON 输出契约时，原始模型文本与交付结果分别保存；只规范化唯一有效 JSON 对象，不修正事实，不增加模型修复调用。旧协议接受纯 JSON 或无前言的单独 JSON 代码块；strict_json 要求纯 JSON。",
        "",
        "| 场景 | 条件 | 原始格式通过 | 原始纯 JSON | 交付格式通过 |",
        "|---|---|---:|---:|---:|",
    ]
    lines += [
        f"| {g['scenario']} | {labels[g['profile']]} | {g['raw_accepted_formats']}/{g['n']} | {g['raw_strict_json_outputs']}/{g['n']} | {g['accepted_formats']}/{g['n']} |"
        for g in groups
    ]
    lines += [
        "",
        "| 场景/轮次 | 单 Session 秒 ÷ V2 秒 | 双方完整成功 | 双方执行成功且事实全对 |",
        "|---|---:|---|---|",
    ]
    for p in pairs:
        multiplier = (
            f"{p['single_over_v2_seconds']:.3f}" if p["valid_speed_comparison"] else "不可比较"
        )
        lines.append(
            f"| {p['scenario']}/r{p['repeat']} | {multiplier} | {p['both_full_success']} | {p['both_executed_and_facts_correct']} |"
        )
    lines += [
        "",
        "倍数大于 1 表示 V2 更快。全量耗时保留失败样本；提速判断应同时查看成功与质量，不能把快速失败算作收益。",
        "",
        "## 样本轨迹",
        "",
        "| 样本 | 秒数 | 子 Session | 发起过模型调用的子 Run | HTTP 峰值 | 工具错误数 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {r['sample_id']} | {r['seconds']:.2f} | {r['child_sessions']} | {r['children_with_model_calls']} | {r['http_peak']} | {len(r['tool_errors'])} |"
        for r in rows
    ]
    lines += [
        "",
        "## 模型编排与用量",
        "",
        "| 自主审计样本 | 父任务 HTTP 次数 | 父 HTTP 累积秒数 | 本地协调 RPC 秒数 | 已知总 Token |",
        "|---|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {r['sample_id']} | {r['parent_http_calls']} | {r['parent_http_seconds_sum']:.2f} | {r['local_coordination_seconds'] or 0:.3f} | {r['known_provider_tokens']:,} |"
        for r in rows
        if r["scenario"] == "autonomous_audit"
    ]
    lines += [
        "",
        "HTTP 累积时间包含客户端、网络和服务等待，不等于纯推理时间；其中区间可与子请求重叠，不能直接相加为额外墙钟开销。协调 RPC 不包括等待子任务。",
    ]
    lines += [
        "",
        f"每场景每条件计划 {plan['repetitions']} 次，属于开发初筛；不构成统计显著提速、质量不下降或开放任务普遍表现的保证。服务负载、缓存和模型随机性未受控制。",
        "",
        f"源码清单已核验；{len(pairing)} 对任务/输入 Hash、配置和处理开关一致性通过。",
        "原始证据：plan.json、report.json、study.log 和 samples/*/{config.json,inputs.json,result.json,trace.jsonl,state.sqlite3}。",
    ]
    (directory / "report.zh.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = analyze(args.directory)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in {"samples", "groups"}},
            ensure_ascii=False,
            indent=2,
        )
    )
    print(json.dumps(result["groups"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
