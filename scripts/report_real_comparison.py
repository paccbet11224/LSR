"""Render a transparent paired real-model report, preserving pilot failures."""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def tool_errors(row):
    path = Path(row["result_file"]).with_name("state.sqlite3")
    with sqlite3.connect("file:" + path.as_posix() + "?mode=ro", uri=True) as database:
        calls = database.execute("SELECT name,status,result FROM tool_calls").fetchall()
    errors = []
    for name, status, result in calls:
        data = json.loads(result) if result else {}
        if data.get("ok") is False or status != "COMPLETED":
            errors.append({"tool": name, "status": status, "error": data.get("error")})
    return errors


def batch_evidence(row):
    path = Path(row["result_file"]).with_name("state.sqlite3")
    with sqlite3.connect("file:" + path.as_posix() + "?mode=ro", uri=True) as database:
        calls = database.execute(
            "SELECT arguments,result FROM tool_calls WHERE name='session_spawn_batch'"
        ).fetchall()
    observed = []
    for arguments, result in calls:
        args = json.loads(arguments)
        if isinstance(args, str):
            args = json.loads(args)
        data = json.loads(result) if result else {}
        observed.append(
            {
                "items": len(args.get("items", [])),
                "omitted_refs": sum(
                    item.get("client_ref") is None for item in args.get("items", [])
                ),
                "ok": data.get("ok"),
            }
        )
    return observed


def pairing_integrity(samples):
    pairs, integrity = {}, []
    for row in samples:
        pairs.setdefault((row["scenario"], row["repeat"]), {})[row["profile"]] = row
    for pair in pairs.values():
        if set(pair) != {"lsr_v1", "lsr_v2"}:
            integrity.append(False)
            continue
        a, b = pair["lsr_v1"], pair["lsr_v2"]
        ca, cb = (
            load(Path(a["result_file"]).parent / "config.json"),
            load(Path(b["result_file"]).parent / "config.json"),
        )
        ca.pop("profile")
        cb.pop("profile")
        integrity.append(
            a["prompt_sha256"] == b["prompt_sha256"]
            and a["input_sha256"] == b["input_sha256"]
            and ca == cb
        )
    return integrity


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from benchmarks.real_grade import factual_grade

    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument("--diagnostic", type=Path, action="append", default=[])
    parser.add_argument("--json-verification", type=Path)
    parser.add_argument("--repair-verification", type=Path)
    parser.add_argument("--json-preflight", type=Path)
    parser.add_argument("--output", type=Path, default=Path("docs/real-v1-v2.md"))
    args = parser.parse_args()
    report, pilot = load(args.input), load(args.pilot)
    samples, meter = report["samples"], report["meter"]
    factual = {}
    for row in samples:
        directory = Path(row["result_file"]).parent
        factual[row["sample_id"]] = factual_grade(
            row["scenario"], row["result"], load(directory / "inputs.json")
        )
    integrity = pairing_integrity(samples)
    assert integrity and all(integrity), "Pairing/configuration integrity failed"
    lines = [
        "# 真实模型 V1/V2 配对测试",
        "",
        f"请求模型：`{report['model']}`，接口主机 `{report['provider_host']}`。所有结果来自真实 HTTP 请求，没有使用 Mock 生成模型决策。",
        "V1 指当前代码的 `lsr_v1` 兼容 profile，V2 指 `lsr_v2` 优化 profile；两者共用正确性和安全修正，不能把本次结果说成历史 0.1.2 二进制的直接比较。",
        f"正式运行使用冻结源码 `{report.get('source_snapshot', '见快照清单')}`，避免同时进行的工作区修改影响样本；协议版本 {report['protocol_version']}，Skill 指纹 `{report.get('skills_sha256')}`。",
        "分阶段保留结果：V4 为完整场景覆盖，发现批量引用契约问题后另以 V5 重测并行；最新修复后的并行结果见后节，不把修复前样本冒称为最新代码的成绩。",
        "",
        "## 公平性与任务范围",
        "",
        f"- 正式阶段 {len(samples)} 个样本；每场景每 profile 计划 {report['repetitions']} 次，按 AB/BA 交替顺序。同一对使用相同数据种子、任务文本、基础指令、业务工具、模型及资源预算；{len(integrity)} 对的任务/数据 Hash 与配置一致性已检查。",
        "- V2 的 batch/dependency/自动 Parallelism Skill/优先调度等是显式处理变量，编排工具可用性因此有差别。V1 保留自身已有的 Session 并行、工具并行和 wait，未强制串行削弱基线。",
        "- 每样本新 Agent、新 Memory Namespace、新数据库与工作区。并发 Run=3、LLM=3、I/O Tool=6；每请求输出上限 4096 Tokens、请求超时 60 秒，每任务截止 180 秒；详细预算见各样本 config.json。",
        "- 业务输入是可复现的合成销售审计记录，模型推理与编排是真实的；没有给工具加入人工延迟。恢复任务在首次只读工具开始后真实关闭并重开 Runtime。",
        "- 质量由独立整数/规则 oracle 按字段评分，并核验输入读取、指定子 Session 数和依赖顺序。格式错误、答案错误、任务协议违例和执行失败分别保留；这不能代表所有开放式写作或真实业务任务的质量。",
        "- 并发峰值来自 HTTP 请求实际在途区间，不用 Session 数代替模型并发。等待整个资金委派范围后才计任务结束。",
        "- HTTP 在途区间重叠只能证明客户端实际并发提交与等待，无法证明第三方服务内部权重推理也同时执行。",
        "- 正式计时包含失败或格式违例样本；失败得更快不代表更高效率。每组仅两次，P95 不具有尾延迟估计价值。V1 本来就允许并行，这个对比不等于并行对串行的加速比。",
        "",
        "## 完整场景阶段结果（V4，批量引用修复前）",
        "",
        "下表为每组中位耗时；事实质量是固定字段检查平均分，不把 JSON 语法当作一个事实字段。完整成功仍使用原始协议：纯 JSON 或无前言的单独 JSON 代码块可解析，额外前言则格式失败。对只有一个 JSON 对象但含前言的答案，离线提取并评分事实，另记格式违规，不能把格式问题说成所有事实错误；原始评分不覆盖。小样本不做统计显著性、普遍提速或质量不下降保证。",
        "",
        "| 场景 | V1 秒 | V2 秒 | V2/V1 | V1 完整成功 | V2 完整成功 | V1 事实质量 | V2 事实质量 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario in dict.fromkeys(r["scenario"] for r in samples):
        a = next(
            (
                r
                for r in report["summary"]
                if r["scenario"] == scenario and r["profile"] == "lsr_v1"
            ),
            None,
        )
        b = next(
            (
                r
                for r in report["summary"]
                if r["scenario"] == scenario and r["profile"] == "lsr_v2"
            ),
            None,
        )
        if a and b:
            qa = [
                factual[r["sample_id"]]["score"]
                for r in samples
                if r["scenario"] == scenario and r["profile"] == "lsr_v1"
            ]
            qb = [
                factual[r["sample_id"]]["score"]
                for r in samples
                if r["scenario"] == scenario and r["profile"] == "lsr_v2"
            ]
            lines.append(
                f"| {scenario} | {a['median_seconds']:.2f} | {b['median_seconds']:.2f} | {b['median_seconds'] / a['median_seconds']:.2f} | {a['task_success_rate']:.0%} ({a['n']}) | {b['task_success_rate']:.0%} ({b['n']}) | {sum(qa) / len(qa):.1%} | {sum(qb) / len(qb):.1%} |"
            )
    lines += [
        "",
        "完整成功包含答案正确、按要求委派/依赖和整个任务范围成功；单纯答案正确不掩盖子任务失败。",
        "",
        "## 稳定性与并行证据",
        "",
        "| Profile | 运行成功 | 完整成功 | HTTP 调用 | 已报告 Tokens | HTTP 非 200/无响应 | 模型在途峰值 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for profile in ["lsr_v1", "lsr_v2"]:
        chosen = [r for r in samples if r["profile"] == profile]
        calls = [r for r in meter if any(r["sample_id"] == s["sample_id"] for s in chosen)]
        lines.append(
            f"| {profile} | {sum(r['execution_succeeded'] for r in chosen)}/{len(chosen)} | {sum(r['task_success'] for r in chosen)}/{len(chosen)} | {len(calls)} | {sum(r['actual_tokens'] or 0 for r in calls)} | {sum(r['status_code'] != 200 for r in calls)} | {max((r['observed_llm_peak'] for r in chosen), default=0)} |"
        )
    recovery_rows = [row for row in samples if row["scenario"] == "recovery"]
    recovered = sum(
        row["contract_checks"].get("recovery_exercised", False)
        and row["contract_checks"].get("no_duplicate_completed_read", False)
        and row["execution_succeeded"]
        for row in recovery_rows
    )
    lines += [
        "",
        f"默认输出模式下，Runtime 关闭后重开并完成读取、未重复完成同一读取的恢复机制检查为 {recovered}/{len(recovery_rows)}；恢复任务的完整成功还额外要求回答格式正确，因此上表两者不可混用。没有测试 OS 断电或服务端内部故障。",
    ]
    lines += [
        "",
        "### 并行/依赖样本明细",
        "",
        "| 样本 | 秒 | HTTP | 子 Session | 在途峰值 | 完整成功 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for r in samples:
        if r["scenario"] in {"parallel_sessions", "dependency_chain", "recovery"}:
            lines.append(
                f"| {r['sample_id']} | {r['latency_seconds']:.2f} | {r['http_calls']} | {r.get('child_sessions', 0)} | {r['observed_llm_peak']} | {r['task_success']} |"
            )
    lines += [
        "",
        "### 并行样本的开销位置",
        "",
        "下表区分父模型交互与本地协调时间。HTTP 耗时之和可因并发大于墙钟；协调 RPC 时间之和也不是额外可直接相加的关键路径。缓存与服务负载未受实验控制，不能把跨阶段差异都归因于一项修复。",
        "",
        "| 样本 | 父 HTTP | 父输入 Tokens | 父输出 Tokens | 全部 HTTP 秒之和 | 协调 RPC 秒之和 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in samples:
        if row["scenario"] != "parallel_sessions":
            continue
        raw = load(Path(row["result_file"]))
        calls = [r for r in meter if r["sample_id"] == row["sample_id"]]
        parent_calls = [r for r in calls if r["run_id"] == raw["root_run_id"]]
        lines.append(
            f"| {row['sample_id']} | {len(parent_calls)} | {sum(r.get('input_tokens') or 0 for r in parent_calls)} | {sum(r.get('output_tokens') or 0 for r in parent_calls)} | {sum(r.get('duration') or 0 for r in calls):.3f} | {row['analysis'].get('coordination_seconds', 0):.3f} |"
        )
    lines += ["", "### 所有失败与不完整项", ""]
    failures = [r for r in samples if not r["task_success"]]
    if not failures:
        lines.append("正式样本中未观察到任务失败；样本规模有限，不能据此估算长期低故障率。")
    for r in failures:
        incorrect = [key for key, ok in r["quality"]["checks"].items() if not ok]
        contract = [key for key, ok in r["contract_checks"].items() if not ok]
        lines.append(
            f"- `{r['sample_id']}`：原始检查未通过 {incorrect}；协议不符 {contract}；Run 错误 {json.dumps(r.get('run_errors', []), ensure_ascii=False)}；额外错误类型 {r.get('error_type')}。原始答案/状态见 result.json。"
        )
        fact = factual[r["sample_id"]]
        lines.append(
            f"  事实重评分：{fact['score']:.1%}；纯 JSON 格式：{fact['strict_json']}；事实全对：{fact['correct']}。"
        )
    lines += ["", "### 工具调用错误（包括已恢复的错误）", ""]
    original_tool_errors = {row["sample_id"]: tool_errors(row) for row in samples}
    for sample_id, errors in original_tool_errors.items():
        if errors:
            lines.append(f"- `{sample_id}`：`{json.dumps(errors, ensure_ascii=False)}`。")
    if not any(original_tool_errors.values()):
        lines.append("此阶段未记录工具错误。HTTP 200、Run 成功与任务完整成功分别统计。")
    statuses = Counter(r["status_code"] for r in meter)
    served = sorted({str(r.get("served_model")) for r in meter})
    cached = sum(r.get("cached_tokens", 0) or 0 for r in meter)
    lines += [
        "",
        "## 用量与试跑保留",
        "",
        f"正式阶段实际 HTTP 请求 {len(meter)}，状态分布 `{dict(statuses)}`，Provider 已报告总 Tokens {sum(r['actual_tokens'] or 0 for r in meter)}，其中记录缓存 Tokens {cached}。请求模型别名与服务返回模型标识分别保留，返回标识为 `{served}`；无法独立验证服务商内部权重或路由。未获取可信单价，不估算金额。",
        f"正式阶段调用上限 {report['max_http_calls']}、Token 预留/结算上限 {report['max_accounted_tokens']}。未知用量按预留保守统计，已计总量 {report['accounted_tokens']}。",
        "",
        "最初试跑也保留，不混入不同协议的正式结果：",
    ]
    for r in pilot["samples"]:
        lines.append(
            f"- `{r['sample_id']}`：{r['latency_seconds']:.2f}s，{r['http_calls']} 次 HTTP，成功 {r['task_success']}；错误 `{json.dumps(r.get('run_errors', []), ensure_ascii=False)}`。"
        )
    for path in args.diagnostic:
        diagnostic = load(path)
        lines += [
            "",
            f"诊断阶段 `{path.as_posix()}`：协议 {diagnostic['protocol_version']}，计划每场景每 profile {diagnostic['repetitions']} 次，保留 {len(diagnostic['samples'])} 个样本、{len(diagnostic['meter'])} 次已持久化请求，上限 {diagnostic['max_http_calls']} 次/{diagnostic['max_accounted_tokens']} Tokens。不同修订、未配对或人工中断项不混入正式比较。matched-v2 因 spawn/send 语义误用人工中止，未结束样本的请求用量可能未全部写入报告；corrected-v3 达到 160 次共享上限，尾部未完成：",
        ]
        for row in diagnostic["samples"]:
            lines.append(
                f"- `{row['sample_id']}`：{row['latency_seconds']:.2f}s，成功 {row['task_success']}，错误 `{json.dumps(row.get('run_errors', []), ensure_ascii=False)}`。"
            )
    lines += [
        "",
        "试跑的输出上限为 1536，任务数据更长，曾出现重复委派与超时；其第二组还受到共享 40 次请求上限截断，所以试跑不能作为 V2 提速/不提速证据。正式阶段双方同时改用 4096 输出上限、更简洁委派说明和同样缩小的数据集，并提高整体实验调用上限；并未只调整其中一个 profile。",
        "",
        "## 修复与复测",
        "",
        "- 试跑出现多次恰好达到 1536 输出上限的响应，触发完整性复核。代码检查与确定性测试确认，原实现会接受 finish_reason=length/content_filter 的工具批次；现已在持久化时拒绝整批执行、保留实际 Usage，并记录 llm.response.incomplete。旧试跑未保存 finish_reason，因此不把截断说成重复委派的已证实唯一原因。",
        "- RPC 的 requested_tools 参数现在说明它要求 permission capability，而非 Provider 函数名；避免模型猜测权限格式。",
        "- 澄清 spawn/spawn_batch 默认自动开始首个 Run，send 会创建新 Run、不会给当前 Run 补输入。修复前真实模型把 send 当作启动/补充消息，造成重复工作与预算耗尽。此修改统一应用于 V1/V2；没有在 Harness 中按任务语义自动去重或硬编码编排。",
        "- 补充兼容 Provider 缓存计数与服务返回模型标识；既保留标准 prompt_tokens_details，也支持兼容的缓存命中计数。",
        "- 去掉未显式声明时对子 Session 自动复制整段父目标的行为，改存 parent_objective_ref；显式 global_objective 与公共 constraints 仍继承。减少无意义上下文，避免孩子重新执行父任务。对应两个回归用例通过。",
        "- 在保留 TXT 的原始 Parallelism Skill 正文后，追加轻量成本指导：可由确定性工具处理的小输入优先单 Session，显式要求隔离子任务时遵守要求，父任务整合结果而非完整重算；不引入强制 Planner、Reviewer、固定图或任务分类器。",
        "- 正式实验使用双方相同的调整后配置，所有失败仍记录，未挑选最好的一次重跑充当平均值。",
        "- 编排自主性保留：如果模型忽略明确的子 Session/依赖要求，则记为任务协议失败；不在 Harness 中检测任务语义后强制重写执行图。本次真实模型结果不能代替确定性依赖调度回归测试。",
        "- 在 V4 冻结快照之外增加显式可选 llm.response_format=json_object，默认关闭，用来给只收 JSON 的应用申请 Provider 格式约束；它不验证字段正确性或自动编排。速度表未启用此选项，单独验证数据不混入。启动接口检查的提示和标记验证也同时适配 JSON。",
        "- 真实并行样本两次暴露 spawn_batch 的 Schema/执行端契约不一致：client_ref 声明可选，执行端却要求所有项必填，模型因此退回逐项创建。现为省略项生成确定、唯一的返回引用，避开显式标签和依赖标识；显式重复标签仍拒绝，原子事务/预算/权限/幂等与依赖校验保持。新增混合匿名/显式标签与依赖重放回归。",
        "- 核心回归 243 项通过（此前 208 项＋本轮 35 项）；记录 reports/real-v1-v2/final-regression.xml。源码 lint/format/compile 检查及 TXT Skill 原文核对另行执行；不把文档索引行数算成测试数。",
        "",
        "## 复现与原始证据",
        "",
        "实验源码快照和 SHA-256 清单另保存在 reports/real-v1-v2/snapshots/{corrected-v3,final-v4,postfix-v5}.zip；各快照仅包含源码、默认项目元数据与评测夹具，不包含本机模型凭据。V5 修复批量匿名引用并支持显式 JSON 选项；其并行复测关闭 JSON 选项，JSON 验证单独启用。未执行的 json-option 初版快照也保留，但不是成绩来源。",
        "",
        "```powershell",
        ".venv\\Scripts\\python.exe -m benchmarks.real_compare --output reports/real-v1-v2/new-run --repetitions 2 --max-calls 200 --max-tokens 1800000",
        f".venv\\Scripts\\python.exe scripts/report_real_comparison.py --input {args.input.as_posix()} --pilot {args.pilot.as_posix()} --output docs/real-v1-v2.md",
        ".venv\\Scripts\\python.exe -m pytest -q",
        "```",
        "",
        "默认复用 `.lsr/launcher/config.toml` 的模型与 Windows 当前账户加密凭据，密钥只在进程环境中短暂使用，不写入报告。输出目录必须为新目录，避免覆盖已有失败证据。真实调用会计入所配置服务的用量。",
        "",
        f"正式数据：`{args.input.as_posix()}`；试跑：`{args.pilot.as_posix()}`；每个 samples 子目录含 task.txt、inputs.json、config.json、result.json、trace.jsonl 和 SQLite。源代码指纹 `{report.get('source_sha256')}`，夹具指纹 `{report.get('cases_sha256')}`。",
        "",
        "这些是小规模真实模型＋可评分夹具的结果，不是开放任务大样本 Benchmark；第三方服务负载、缓存、网络与模型随机性仍会影响耗时。",
    ]
    repair_factual, repaired_tool_errors = {}, {}
    if args.repair_verification:
        repaired = load(args.repair_verification)
        repair_integrity = pairing_integrity(repaired["samples"])
        assert repair_integrity and all(repair_integrity), "Repair pairing integrity failed"
        assert repaired["cases_sha256"] == report["cases_sha256"]
        lines += [
            "",
            "## 批量引用修复后的重点并行复测（V5）",
            "",
            f"数据 `{args.repair_verification.as_posix()}`，源码 `{repaired['source_snapshot']}`。每 profile 两次，同一数据/指令/预算，AB/BA 换序；{len(repair_integrity)} 对 Hash 与配置一致性通过。所有新样本均保留，不用最好的一次替换 V4。JSON 格式选项关闭。",
            "",
            "| 样本 | 秒 | HTTP | 子 Session | 在途峰值 | 事实质量 | 完整成功 | 工具错误数 |",
            "|---|---:|---:|---:|---:|---:|---|---:|",
        ]
        repair_error_lines = []
        observed_batches = {}
        for row in repaired["samples"]:
            grade = factual_grade(
                row["scenario"],
                row["result"],
                load(Path(row["result_file"]).parent / "inputs.json"),
            )
            errors = tool_errors(row)
            repair_factual[row["sample_id"]] = grade
            repaired_tool_errors[row["sample_id"]] = errors
            observed_batches[row["sample_id"]] = batch_evidence(row)
            lines.append(
                f"| {row['sample_id']} | {row['latency_seconds']:.2f} | {row['http_calls']} | {row['child_sessions']} | {row['observed_llm_peak']} | {grade['score']:.1%} | {row['task_success']} | {len(errors)} |"
            )
            if errors:
                repair_error_lines.append(
                    f"\n工具错误 `{row['sample_id']}`：`{json.dumps(errors, ensure_ascii=False)}`。\n"
                )
        lines += repair_error_lines
        lines += [
            "",
            "| Profile | n | 中位秒数 | 中位 HTTP 次数 | 完整成功率 |",
            "|---|---:|---:|---:|---:|",
        ]
        for row in repaired["summary"]:
            lines.append(
                f"| {row['profile']} | {row['n']} | {row['median_seconds']:.2f} | {row['median_http_calls']} | {row['task_success_rate']:.0%} |"
            )
        lines += [
            "",
            "这组检验具体接口修复与并行行为，样本仍很少。两版均可并行；速度差还受模型输出、缓存和服务负载影响。即使去掉 RPC 错误，也不保证模型不重复分析或遵守输出格式。",
        ]
        lines += ["", "实际批量调用证据（空列表代表模型未选择 batch，并非接口失败）：", ""]
        for sample_id, evidence in observed_batches.items():
            lines.append(f"- `{sample_id}`：`{json.dumps(evidence)}`。")
        repaired_by_profile = {row["profile"]: row for row in repaired["summary"]}
        a, b = repaired_by_profile["lsr_v1"], repaired_by_profile["lsr_v2"]
        ratio = b["median_seconds"] / a["median_seconds"]
        highlight = f"最新 V5 并行复测（每版 n=2）：V1 中位 {a['median_seconds']:.2f}s，V2 {b['median_seconds']:.2f}s，V2/V1={ratio:.2f}。这是本组观察值，不能保证普遍提速。"
        lines[lines.index("## 公平性与任务范围") : lines.index("## 公平性与任务范围")] = [
            highlight,
            "",
        ]
    if args.json_verification:
        verification = load(args.json_verification)
        assert all(pairing_integrity(verification["samples"])), "JSON pairing integrity failed"
        for row in verification["samples"]:
            config = load(Path(row["result_file"]).parent / "config.json")
            assert config["llm"]["response_format"] == "json_object"
        lines += [
            "",
            "## 显式 JSON 输出兼容性复测（单独阶段）",
            "",
            f"数据 `{args.json_verification.as_posix()}`：共 {len(verification['samples'])} 个样本、{len(verification['meter'])} 次 HTTP。双方仅在此阶段同时显式设置 response_format=json_object；单独验证语法和工具恢复兼容性，不据此比较默认模式的速度。",
            "",
            "| 样本 | 运行成功 | 完整成功 | 纯 JSON | 事实全对 | 必需输入已读 | 恢复已执行 |",
            "|---|---|---|---|---|---|---|",
        ]
        for row in verification["samples"]:
            grade = factual_grade(
                row["scenario"],
                row["result"],
                load(Path(row["result_file"]).parent / "inputs.json"),
            )
            lines.append(
                f"| {row['sample_id']} | {row['execution_succeeded']} | {row['task_success']} | {grade['strict_json']} | {grade['correct']} | {row['contract_checks'].get('authorized_inputs_read')} | {row.get('recovery_exercised')} |"
            )
        lines += [
            "",
            "格式参数是否真正被服务遵守以这些原始响应为准；不能把仅 HTTP 200 当作严格格式支持。对其他 Provider 仍需独立验证，不静默回退。",
            "本次 JSON 诊断的两个恢复任务均未读取必需输入、未触发恢复，答案事实未通过；启动预检也在原生工具调用阶段失败。因此没有把 JSON 模式作为解决当前工具任务格式稳定性的有效方案，默认继续关闭。不把正文里的 JSON 工具描述伪装成 native tool_calls，也不为了获得通过结果而强制改写模型编排。",
            "",
            "```powershell",
            ".venv\\Scripts\\python.exe -m benchmarks.real_compare --json-output --scenarios direct recovery --repetitions 1 --max-calls 30 --max-tokens 250000 --output reports/real-v1-v2/new-json-check",
            "```",
        ]
    if args.json_preflight:
        preflight = load(args.json_preflight)
        lines += [
            "",
            f"JSON 模式启动三步协议检查：成功 {preflight['success']}，{preflight['calls']} 次请求，阶段 `{preflight['stage']}`，耗时 {preflight['duration_seconds']:.2f}s；诊断：{preflight['message']} 数据 `{args.json_preflight.as_posix()}`。",
        ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    args.output.with_suffix(".json").write_text(
        json.dumps(
            {
                "paired_integrity": all(integrity),
                "factual_grades": factual,
                "tool_errors": original_tool_errors,
                "repair_factual_grades": repair_factual,
                "repair_tool_errors": repaired_tool_errors,
                "batch_evidence": observed_batches if args.repair_verification else {},
                "repair_summary": repaired["summary"] if args.repair_verification else [],
                "phases": {
                    "comprehensive": str(args.input),
                    "repair": str(args.repair_verification) if args.repair_verification else None,
                    "json": str(args.json_verification) if args.json_verification else None,
                },
                "summary": report["summary"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "samples": len(samples),
                "paired_integrity": all(integrity),
            }
        )
    )


if __name__ == "__main__":
    main()
