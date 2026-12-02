"""Run the complete pinned RealMem cohort with autonomous V2 and one-context control.

Examples (all output stays on D: when run from this repository):
  python -m benchmarks.realmem.suite inventory --data .cache/realmem/COMMIT
  python -m benchmarks.realmem.suite run --data ... --output ... --config ... --real --unlimited
"""

import argparse
import asyncio
import json
import logging
import statistics
import time
from pathlib import Path

from benchmarks.real_compare import credentials
from lsr.tracing import peak, union_duration

from .__main__ import write_json
from .autonomous import CONDITIONS, VERSION, AutonomousEpisode, code_hash
from .journal import JournalMeter, JournalProvider
from .protocol import Episode, fingerprint
from .quality import compare, grade_one, ground_truth, rubric, verified_files


def cohort(data, max_dialogues=None):
    paths = verified_files(data)
    result = []
    for path in paths:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if max_dialogues is not None:
            raw["dialogues"] = raw["dialogues"][:max_dialogues]
        ep = Episode.from_dict(raw)
        result.append((path.stem.removesuffix("_dialogues_256k"), ep, raw))
    return result


def inventory(items):
    return dict(
        personas=len(items),
        sessions=sum(e.kind == "observe" for _, ep, _ in items for e in ep.events),
        queries=sum(e.kind == "query" for _, ep, _ in items for e in ep.events),
        files=[
            dict(
                persona=name,
                episode_digest=ep.digest,
                sessions=sum(e.kind == "observe" for e in ep.events),
                queries=sum(e.kind == "query" for e in ep.events),
            )
            for name, ep, _ in items
        ],
    )


def workload_metrics(records, meter, episode):
    requests = [r for r in meter.requests if r["sample_id"].startswith(episode.digest[:12] + "/")]
    modes = {}
    for mode in CONDITIONS:
        events = records[mode]
        http = [r for r in requests if f"/{mode}/" in r["sample_id"]]
        root_ids = {e["root_run_id"] for e in events}
        intervals = [
            (r["started_at"], r["started_at"] + r["duration"])
            for r in http
            if r["duration"] is not None
        ]
        modes[mode] = dict(
            completed_events=len(events),
            expected_events=len(episode.events),
            successful_roots=sum(e["root_success"] for e in events),
            all_runs_success=sum(e["all_runs_success"] for e in events),
            invalid_outputs=sum(not e["output_valid"] for e in events),
            queries=sum(e["kind"] == "query" for e in events),
            delegated_runs=sum(e["delegated_runs"] for e in events),
            native_delegation_calls=sum(e["native_delegation_calls"] for e in events),
            reuse_calls=sum(e["reuse_calls"] for e in events),
            continued_existing_sessions=sum(
                e.get("continued_existing_sessions", 0) for e in events
            ),
            events_with_delegation=sum(e["delegated_runs"] > 0 for e in events),
            events_with_overlapping_runs=sum(
                e["analysis"]["peak_concurrent_runs"] > 1 for e in events
            ),
            peak_overlapping_http_requests=peak(intervals),
            http_busy_union_seconds=union_duration(intervals),
            parent_http_seconds=sum(r["duration"] or 0 for r in http if r["run_id"] in root_ids),
            worker_http_seconds=sum(
                r["duration"] or 0 for r in http if r["run_id"] not in root_ids
            ),
            requests=len(http),
            actual_tokens=sum(r["actual_tokens"] or 0 for r in http),
            unknown_usage_requests=sum(r["actual_tokens"] is None for r in http),
            cohort_admission_wait_seconds=sum(
                r.get("cohort_admission_wait_seconds", 0) for r in http
            ),
            cohort_cooldown_wait_seconds=sum(
                r.get("cohort_cooldown_wait_seconds", 0) for r in http
            ),
            elapsed_seconds=sum(e["elapsed_seconds"] for e in events),
            observation_seconds=sum(e["elapsed_seconds"] for e in events if e["kind"] == "observe"),
            query_seconds=sum(e["elapsed_seconds"] for e in events if e["kind"] == "query"),
            median_query_seconds=statistics.median(
                [e["elapsed_seconds"] for e in events if e["kind"] == "query"]
            )
            if any(e["kind"] == "query" for e in events)
            else None,
            resumed_events=sum(e["resumed_event"] for e in events),
            coordination_seconds=sum(e["analysis"]["coordination_seconds"] for e in events),
        )
    return modes


async def generate_pair(index, name, episode, settings, output, meter, identity, progress):
    methods, records, failures = {}, {m: [] for m in CONDITIONS}, {}
    setup, shutdown = {}, {}
    pair_start = time.monotonic()
    try:
        for mode in CONDITIONS:
            setup_started = time.monotonic()
            method = AutonomousEpisode(
                settings,
                episode,
                mode,
                output / name / mode,
                lambda s, e: JournalProvider(s.llm, meter, "initializing"),
                identity=identity,
            )
            methods[mode] = method
            await method.open()
            setup[mode] = time.monotonic() - setup_started
        for event in episode.events:
            # Adjacent within-persona pairs with alternating AB/BA order; no hardcoded
            # cognition, batching of conversations or lookahead into future observations.
            order = CONDITIONS if (index + event.ordinal) % 2 == 0 else tuple(reversed(CONDITIONS))
            for mode in order:
                if mode in failures:
                    continue
                try:
                    report = await methods[mode].process(event)
                    records[mode].append(report)
                    if event.kind == "observe" and not report["root_success"]:
                        failures[mode] = dict(
                            ordinal=event.ordinal,
                            reason="Observation root failed; later queries retained as missing",
                        )
                except Exception as exc:
                    failures[mode] = dict(
                        ordinal=event.ordinal, reason=f"{type(exc).__name__}: {exc}"
                    )
                progress[name] = dict(
                    event=event.ordinal,
                    total=len(episode.events),
                    dialogue=event.session_index,
                    mode=mode,
                    failures=failures.copy(),
                )
                write_json(output / "progress.json", dict(personas=progress, meter=meter.summary()))
            if len(failures) == len(CONDITIONS):
                break
        for mode, method in methods.items():
            close_started = time.monotonic()
            await method.close()
            shutdown[mode] = time.monotonic() - close_started
        metrics = workload_metrics(records, meter, episode)
        for mode in CONDITIONS:
            metrics[mode]["setup_seconds"] = setup[mode]
            metrics[mode]["shutdown_seconds"] = shutdown[mode]
            metrics[mode]["elapsed_seconds"] += setup[mode] + shutdown[mode]
        pair = dict(
            persona=name,
            episode_digest=episode.digest,
            expected_events=len(episode.events),
            expected_queries=sum(e.kind == "query" for e in episode.events),
            failures=failures,
            conditions=records,
            metrics=metrics,
            invocation_seconds=time.monotonic() - pair_start,
        )
        write_json(output / name / "pair.json", pair)
        # Export every query, including missing answers, in the official question-key format.
        for mode in CONDITIONS:
            by_id = {r["query_id"]: r for r in records[mode] if r["kind"] == "query"}
            exported = {}
            for e in episode.events:
                if e.kind != "query":
                    continue
                question = e.payload["question"]
                if question in exported:
                    raise ValueError(
                        "Duplicate question would be lost by official question-key export"
                    )
                r = by_id.get(e.query_id, {})
                exported[question] = dict(
                    id=e.query_id,
                    question=question,
                    generated_answer=r.get("answer") or "",
                    ranked_items=[],
                    evidence_used=r.get("source_refs", []),
                )
            write_json(output / name / mode / "generation_results.json", exported)
        return pair
    finally:
        for method in methods.values():
            await method.close()


async def grade_pair(name, episode, raw, pair, rules, settings, meter, output):
    truths = ground_truth(raw)
    records = {
        mode: {r["query_id"]: r for r in pair["conditions"][mode] if r["kind"] == "query"}
        for mode in CONDITIONS
    }
    rows = []
    provider = JournalProvider(settings.llm, meter, "grading")
    try:
        for index, e in enumerate(e for e in episode.events if e.kind == "query"):
            row = dict(query_id=e.query_id)
            for mode in CONDITIONS if index % 2 == 0 else tuple(reversed(CONDITIONS)):
                r = records[mode].get(e.query_id, {})
                answer = r.get("answer") or ""
                graded = await grade_one(
                    provider,
                    rules,
                    truths[e.query_id],
                    answer,
                    output / name / mode / "grades" / f"{e.ordinal:05d}.json",
                    settings.llm.model,
                    f"judge/{name}/{mode}/{e.ordinal}",
                )
                row[mode] = dict(
                    score=graded["score"],
                    answer_present=bool(answer.strip()),
                    output_valid=r.get("output_valid", False),
                    judge_error=graded["error"],
                )
            rows.append(row)
    finally:
        await provider.close()
    complete = not pair["failures"] and all(
        len(pair["conditions"][m]) == len(episode.events)
        and all(
            r["completed"] and r["root_success"] and r["output_valid"] and not r["resumed_event"]
            for r in pair["conditions"][m]
        )
        for m in CONDITIONS
    )
    result = dict(
        persona=name,
        queries=rows,
        complete=complete,
        timing={m: pair["metrics"][m]["elapsed_seconds"] for m in CONDITIONS},
        query_timing={m: pair["metrics"][m]["query_seconds"] for m in CONDITIONS},
    )
    write_json(output / name / "quality.json", result)
    return result


async def execute(args, settings, items, meter, binding):
    started = time.monotonic()
    progress = {}
    semaphore = asyncio.Semaphore(args.lanes)

    async def one(index, item):
        name, episode, _ = item
        async with semaphore:
            if args.phase == "grade":
                return json.loads((args.output / name / "pair.json").read_text(encoding="utf-8"))
            pair = await generate_pair(
                index, name, episode, settings, args.output, meter, binding["code"], progress
            )
            print(
                json.dumps(
                    dict(
                        persona=name,
                        phase="generation_complete",
                        failures=pair["failures"],
                        meter=meter.summary(),
                    )
                ),
                flush=True,
            )
            return pair

    pairs = await asyncio.gather(*(one(i, item) for i, item in enumerate(items)))
    generated = dict(
        version=VERSION,
        scope="full" if args.max_dialogues is None and not args.persona else "subset",
        inventory=inventory(items),
        pairs=[{k: v for k, v in p.items() if k != "conditions"} for p in pairs],
        meter=meter.summary(),
        generation_invocation_seconds=time.monotonic() - started,
        lanes=args.lanes,
        quality=None,
    )
    write_json(args.output / "report.json", generated)
    if args.phase != "generate":
        # Grading begins after all generation: judge load cannot affect generation timings.
        rules = rubric(args.data)

        async def grade(item, pair):
            async with semaphore:
                name, ep, raw = item
                result = await grade_pair(name, ep, raw, pair, rules, settings, meter, args.output)
                print(
                    json.dumps(dict(persona=name, phase="grading_complete", meter=meter.summary())),
                    flush=True,
                )
                return result

        quality = await asyncio.gather(
            *(grade(item, pair) for item, pair in zip(items, pairs, strict=True))
        )
        generated["quality"] = compare(quality)
        held_out = [p for p in quality if p["persona"] != "Oliver_Smith"]
        generated["quality_excluding_development_persona"] = compare(held_out) if held_out else None
        generated["development_exposure"] = {
            "persona": "Oliver_Smith",
            "prefix_dialogues": 3,
            "queries": 1,
        }
        generated["meter"] = meter.summary()
        generated["invocation_seconds"] = time.monotonic() - started
        write_json(args.output / "report.json", generated)
    write_summary(args.output, generated)
    print(
        json.dumps(
            dict(
                report=str((args.output / "report.json").resolve()),
                meter=meter.summary(),
                quality=generated["quality"],
            ),
            ensure_ascii=False,
        ),
        flush=True,
    )


def write_summary(directory, report):
    quality = report.get("quality")
    lines = [
        "# RealMem 自主 V2 完整对照",
        "",
        f"范围：{report['scope']}；{report['inventory']['personas']} 人物、{report['inventory']['sessions']} 段会话、{report['inventory']['queries']} 个查询/条件。",
        f"独立人物并发 {report['lanes']}，整个实验最多 3 个并发模型请求；时间包含共享 API 排队和重试。",
        "",
        "| 条件 | 完成事件 | 真正子 Run | 旧 Session 继续次数 | 请求数（生成） | 实际 Token（生成） | 累计端到端秒 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in CONDITIONS:
        rows = [p["metrics"][mode] for p in report["pairs"]]
        sums = {
            k: sum(r.get(k, 0) for r in rows)
            for k in (
                "completed_events",
                "delegated_runs",
                "continued_existing_sessions",
                "requests",
                "actual_tokens",
                "elapsed_seconds",
            )
        }
        lines.append(
            f"| {mode} | {sums['completed_events']} | {sums['delegated_runs']} | {sums['continued_existing_sessions']} | {sums['requests']} | {sums['actual_tokens']} | {sums['elapsed_seconds']:.2f} |"
        )
    lines += ["", "累计端到端时间是每事件耗时之和，不是并发人物整批的墙钟时间。", ""]
    if quality:
        lines += [
            "| 条件 | QA 均分（0–3） | 满分率 | 未提交答案 | 无效输出 | 已评分 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for mode in CONDITIONS:
            r = quality["modes"][mode]
            lines.append(
                f"| {mode} | {r['mean_qa_score']} | {r['perfect_rate']} | {r['missing_answers']} | {r['invalid_outputs']} | {r['scored']}/{r['queries']} |"
            )
        lines += [
            "",
            f"归一化 QA 差值（V2 − 单 session）：{quality['qa_difference_v2_minus_single']}，人物簇 bootstrap 95% 区间：{quality['qa_difference_cluster_bootstrap_95']}。",
            f"按 -0.02 质量界，非劣性是否得到支持：{quality['quality_noninferiority_established']}。",
            f"完整工作量时间比（单 session / V2，>1 表示 V2 快）：{quality['full_workload_speedup_single_over_v2']}；95% 区间：{quality['speedup_cluster_bootstrap_95']}。",
            f"完整运行：{quality['complete']}；全部评分完成：{quality['all_graded']}；提速是否得到支持：{quality['speedup_demonstrated']}。",
            "",
            "评分使用原始 RealMem QA 提示、完整候选答案与参考记忆，judge 同样为 deepseek-v4-flash；不是独立评审或官方固定模型成绩。",
            "Oliver_Smith 前 3 段曾用于开发冒烟；JSON 报告还提供排除该人物的敏感性分析。",
        ]
    else:
        lines += ["尚未完成质量评分，不能下质量不下降或有效提速结论。"]
    lines += [
        "",
        f"本轮含重试/评分的实际请求：{report['meter']['requests']}；已知实际 Token：{report['meter']['actual_tokens']}；Usage 未知尝试：{report['meter']['unknown_usage_requests']}。",
        "此前冒烟和中止的并发负载探测分别保留独立账本，不计作本轮正式成绩。",
        "完整指标见 report.json；逐题完整输出、评分与原始 trace 在各人物/条件目录；HTTP 原文和用量见 accounting。",
        "",
    ]
    (directory / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["inventory", "run"])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--unlimited", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--lanes", type=int, default=1)
    parser.add_argument("--max-dialogues", type=int)
    parser.add_argument("--persona", action="append")
    parser.add_argument("--phase", choices=["generate", "grade", "all"], default="all")
    args = parser.parse_args()
    if args.lanes < 1 or (args.max_dialogues is not None and args.max_dialogues < 1):
        parser.error("Positive lane/dialogue counts required")
    items = cohort(args.data, args.max_dialogues)
    if args.persona:
        if set(args.persona) - {item[0] for item in items}:
            parser.error("Unknown persona")
        items = [item for item in items if item[0] in args.persona]
    if args.command == "inventory":
        print(json.dumps(inventory(items), indent=2))
        return
    if not (args.real and args.unlimited and args.config and args.output):
        parser.error(
            "Real runs require --real --unlimited --config --output; unlimited must be explicitly authorized"
        )
    if args.output.exists() and any(args.output.iterdir()) and not args.resume:
        parser.error("Choose an empty output directory or --resume")
    if args.resume and not (args.output / "binding.json").is_file():
        parser.error("Cannot resume without original experiment binding")
    args.output.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.WARNING)
    with credentials(args.config) as settings:
        settings.llm.temperature = 0
        settings.llm.timeout = 120
        settings.llm.max_retries = 2
        binding = dict(
            version=VERSION,
            code=code_hash(),
            inventory=inventory(items),
            lanes=args.lanes,
            provider=fingerprint(settings.llm.model_dump(mode="json")),
            quality_margin=0.02,
            total_budget="explicitly_uncapped",
            cohort_http_concurrency_limit=3,
        )
        path = args.output / "binding.json"
        if path.exists():
            if json.loads(path.read_text(encoding="utf-8")) != binding:
                raise ValueError("Cohort resume binding mismatch")
        else:
            write_json(path, binding)
        meter = JournalMeter(args.output / "accounting")
        asyncio.run(execute(args, settings, items, meter, binding))


if __name__ == "__main__":
    main()
