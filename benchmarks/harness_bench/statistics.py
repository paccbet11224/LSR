"""Task-cluster paired bootstrap; repeated trials are not independent tasks."""

import math
import random
from statistics import mean, stdev


def quantile(values, q):
    values = sorted(values)
    if not values:
        return None
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def bootstrap(clusters, iterations=10000, seed=42):
    if not clusters:
        return {
            "estimate": None,
            "ci95": [None, None],
            "one_sided_lower95": None,
            "n_tasks": 0,
            "effect_size_dz": None,
        }
    values = list(clusters.values())
    rng = random.Random(seed)
    samples = [mean(rng.choices(values, k=len(values))) for _ in range(iterations)]
    sd = stdev(values) if len(values) > 1 else 0
    return {
        "estimate": mean(values),
        "ci95": [quantile(samples, 0.025), quantile(samples, 0.975)],
        "one_sided_lower95": quantile(samples, 0.05),
        "n_tasks": len(values),
        "effect_size_dz": mean(values) / sd if sd else None,
        "degenerate": len(values) < 2 or sd == 0,
    }


def paired(records, baseline, candidate, margin=0.02, iterations=10000, seed=42):
    records = [
        r
        for r in records
        if r.get("evidence_kind") == "official_model_trial" and r.get("phase", "formal") == "formal"
    ]
    lookup = {}
    for r in records:
        key = (r["task_id"], r["repetition"], r["profile"])
        if key in lookup:
            raise ValueError("Duplicate paired cell; adjudicate attempts before analysis")
        lookup[key] = r
    metrics = {
        name: {}
        for name in (
            "score_difference",
            "latency_difference",
            "speedup",
            "token_difference",
            "full_credit_difference",
            "threshold_success_difference",
        )
    }
    missing = 0
    for (task, repetition, profile), a in lookup.items():
        if profile != baseline:
            continue
        b = lookup.get((task, repetition, candidate))
        if b is None:
            missing += 1
            continue
        for name, field in [
            ("score_difference", "official_score"),
            ("latency_difference", "end_to_end_latency"),
            ("token_difference", "total_tokens"),
            ("full_credit_difference", "full_credit"),
            ("threshold_success_difference", "threshold_success"),
        ]:
            if a.get(field) is not None and b.get(field) is not None:
                metrics[name].setdefault(task, []).append(float(b[field]) - float(a[field]))
        if all(
            r.get("threshold_success")
            and r.get("terminal_status") == "completed"
            and r.get("end_to_end_latency", 0) > 0
            for r in [a, b]
        ):
            metrics["speedup"].setdefault(task, []).append(
                a["end_to_end_latency"] / b["end_to_end_latency"]
            )
    result = {
        "baseline": baseline,
        "candidate": candidate,
        "missing_pairs": missing,
        "non_inferiority_margin": margin,
        "bootstrap_iterations": iterations,
        "seed": seed,
        "analysis": "task-cluster percentile bootstrap; intention-to-treat matched profiles; speedup restricted to mutually completed score>=0.8 pairs",
    }
    for name, tasks in metrics.items():
        result[name] = bootstrap({t: mean(v) for t, v in tasks.items()}, iterations, seed)
    low = result["score_difference"]["one_sided_lower95"]
    result["non_inferiority_supported"] = (
        low is not None
        and low > -margin
        and result["score_difference"]["n_tasks"] >= 60
        and not missing
    )
    result["pilot_caution"] = result["score_difference"]["n_tasks"] < 60
    return result
