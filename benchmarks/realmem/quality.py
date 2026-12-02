"""Blind QA scoring with the pinned upstream rubric, plus paired statistics."""

import ast
import hashlib
import json
import random
import statistics
from pathlib import Path

from lsr.models import LLMRequest
from lsr.output import json_object

from .__main__ import write_json
from .autonomous import CONDITIONS
from .protocol import fingerprint


def verified_files(data_directory):
    manifest = json.loads(
        (Path(__file__).parent / "upstream_manifest.json").read_text(encoding="utf-8")
    )
    for item in manifest["files"]:
        path = data_directory / Path(item["path"]).name
        data = path.read_bytes()
        digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if digest != item["sha"]:
            raise ValueError(f"Pinned upstream blob mismatch: {path.name}")
    return [
        data_directory / Path(f["path"]).name
        for f in manifest["files"]
        if f["path"].startswith("dataset/")
    ]


def rubric(data_directory):
    tree = ast.parse(
        (data_directory / "compute_llm_metrics_for_realmem.py").read_text(encoding="utf-8")
    )
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "QA_eval_prompt" for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("Pinned upstream QA rubric not found")


def ground_truth(data):
    result = {}
    for index, session in enumerate(data["dialogues"], 1):
        turns = session["dialogue_turns"]
        for position, turn in enumerate(turns, 1):
            if not turn.get("is_query"):
                continue
            qid = turn.get("query_id") or f"query-{index}-{position}"
            following = next((t for t in turns[position:] if t["speaker"] == "Assistant"), {})
            memory = "\n".join(
                m.get("content", "") for m in following.get("memory_used", []) if m.get("content")
            )
            result[qid] = dict(
                question=turn["content"].strip(),
                answer=following.get("content", "").strip(),
                memory=memory or "No specific memory annotation found.",
            )
    return result


def judge_prompt(rules, truth, candidate):
    # Exact upstream QA prompt construction. No condition, timing or method label.
    return f"""{rules}

### Input Data
1. Query: {truth["question"]}
2. User-related Memory: {truth["memory"]}
3. Reference Answer: {truth["answer"]}
4. Candidate Answer: {candidate}
"""


async def grade_one(provider, rules, truth, candidate, destination, model, sample_id):
    prompt = judge_prompt(rules, truth, candidate)
    binding = fingerprint(dict(prompt=prompt, model=model, temperature=0, max_output_tokens=2048))
    if destination.exists():
        saved = json.loads(destination.read_text(encoding="utf-8"))
        if saved["binding"] != binding:
            raise ValueError("Grading resume mismatch")
        return saved
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not candidate or not candidate.strip():
        result = dict(
            binding=binding, score=0, reason="No submitted answer", error=None, request_made=False
        )
    else:
        provider.sample_id = sample_id
        try:
            response = await provider.generate(
                LLMRequest(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0,
                    max_output_tokens=2048,
                    timeout=120,
                )
            )
            if response.finish_reason == "length":
                raise ValueError("Judge output truncated")
            parsed = json.loads(json_object(response.content))
            if (
                type(parsed.get("score")) is not int
                or parsed["score"] not in range(4)
                or not isinstance(parsed.get("reason"), str)
            ):
                raise ValueError("Invalid judge score/reason")
            result = dict(
                binding=binding,
                **parsed,
                error=None,
                request_made=True,
                raw_output=response.content,
            )
        except Exception as exc:
            # Unknown judge results are NOT silently dropped or converted into failures.
            result = dict(
                binding=binding,
                score=None,
                reason=None,
                error=f"{type(exc).__name__}: {exc}",
                request_made=True,
            )
    write_json(destination, result)
    return result


def interval(values, low=0.025, high=0.975):
    ordered = sorted(values)
    return [ordered[int((len(ordered) - 1) * p)] for p in (low, high)]


def compare(personas, *, margin=0.02):
    """Queries are correlated within a persona: bootstrap complete personas."""
    modes = {}
    for mode in CONDITIONS:
        rows = [r[mode] for p in personas for r in p["queries"]]
        known = [r["score"] for r in rows if r["score"] is not None]
        modes[mode] = dict(
            queries=len(rows),
            scored=len(known),
            mean_qa_score=statistics.mean(known) if known else None,
            normalized_qa=statistics.mean(known) / 3 if known else None,
            perfect_rate=sum(s == 3 for s in known) / len(known) if known else None,
            zero_rate=sum(s == 0 for s in known) / len(known) if known else None,
            missing_answers=sum(not r["answer_present"] for r in rows),
            invalid_outputs=sum(not r["output_valid"] for r in rows),
            all_queries_graded=len(known) == len(rows),
            generation_seconds=sum(p["timing"][mode] for p in personas),
            query_seconds=sum(p["query_timing"][mode] for p in personas),
        )
    complete = bool(personas) and all(p["complete"] for p in personas)
    all_graded = all(m["all_queries_graded"] for m in modes.values())
    eligible = bool(personas) and all_graded and all(p["queries"] for p in personas)
    inference_eligible = eligible and len(personas) >= 5
    deltas, ratios = [], []
    randomizer = random.Random(20261202)
    if inference_eligible:
        for _ in range(10000):
            batch = randomizer.choices(personas, k=len(personas))
            pairs = [r for p in batch for r in p["queries"]]
            deltas.append(
                statistics.mean(
                    (r[CONDITIONS[1]]["score"] - r[CONDITIONS[0]]["score"]) / 3 for r in pairs
                )
            )
            times = [sum(p["timing"][m] for p in batch) for m in CONDITIONS]
            if complete and times[1]:
                ratios.append(times[0] / times[1])
    quality_interval = interval(deltas) if deltas else None
    return dict(
        modes=modes,
        complete=complete,
        all_graded=all_graded,
        quality_margin_normalized=margin,
        persona_clusters=len(personas),
        inference_eligible=inference_eligible,
        qa_difference_v2_minus_single=(
            modes[CONDITIONS[1]]["normalized_qa"] - modes[CONDITIONS[0]]["normalized_qa"]
        )
        if eligible
        else None,
        qa_difference_cluster_bootstrap_95=quality_interval,
        quality_noninferiority_established=bool(
            quality_interval and quality_interval[0] >= -margin
        ),
        full_workload_speedup_single_over_v2=modes[CONDITIONS[0]]["generation_seconds"]
        / modes[CONDITIONS[1]]["generation_seconds"]
        if complete and modes[CONDITIONS[1]]["generation_seconds"]
        else None,
        speedup_cluster_bootstrap_95=interval(ratios) if ratios else None,
        speedup_demonstrated=bool(ratios and interval(ratios)[0] > 1),
        caveat="One frozen pass is not repeated-run or cross-model evidence. Fewer than 5 persona clusters suppress inference; unknown grades prevent quality conclusions; resumed/incomplete episodes prevent speed claims. Missing answers are scored zero, never removed.",
    )
