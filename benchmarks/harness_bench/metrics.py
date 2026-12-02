"""Outcome denominators, latency distributions and empirical Pareto trade-offs."""

from collections import Counter
from statistics import mean

from .statistics import quantile

FAILURES = {
    "MODEL_FAILURE",
    "TOOL_FAILURE",
    "TASK_INCOMPLETE",
    "INVALID_ARTIFACT",
    "BUDGET_EXCEEDED",
    "TIMEOUT",
    "RATE_LIMIT_FAILURE",
    "RUNTIME_FAILURE",
    "ENVIRONMENT_FAILURE",
    "GRADER_FAILURE",
    "SECURITY_VIOLATION",
}


def classify(status, error=""):
    if status == "timeout":
        return "TIMEOUT"
    if "budget" in error.lower():
        return "BUDGET_EXCEEDED"
    return {
        "model_error": "MODEL_FAILURE",
        "protocol_error": "MODEL_FAILURE",
        "infrastructure_error": "ENVIRONMENT_FAILURE",
        "runtime_error": "RUNTIME_FAILURE",
        "grader_error": "GRADER_FAILURE",
    }.get(status)


def aggregate(records):
    result = {}
    for profile in sorted({r["profile"] for r in records}):
        rows = [r for r in records if r["profile"] == profile]
        official = [r for r in rows if r.get("evidence_kind") == "official_model_trial"]
        scored = [r for r in official if r.get("official_score") is not None]
        latency = [r["end_to_end_latency"] for r in rows if r.get("end_to_end_latency") is not None]
        costs = [r["api_cost"] for r in rows if r.get("api_cost") is not None]
        result[profile] = {
            "trials": len(rows),
            "official_trials": len(official),
            "scorable_trials": len(scored),
            "mean_official_score": mean(r["official_score"] for r in scored) if scored else None,
            "full_credit_rate": sum(bool(r.get("full_credit")) for r in official) / len(official)
            if official
            else None,
            "threshold_success_rate": sum(bool(r.get("threshold_success")) for r in official)
            / len(official)
            if official
            else None,
            "mean_latency": mean(latency) if latency else None,
            "p50_latency": quantile(latency, 0.5),
            "p90_latency": quantile(latency, 0.9),
            "p95_latency": quantile(latency, 0.95),
            "max_latency": max(latency) if latency else None,
            "timeout_rate": sum(r["terminal_status"] == "timeout" for r in rows) / len(rows),
            "total_tokens": sum(r["total_tokens"] for r in rows)
            if all(r.get("total_tokens") is not None for r in rows)
            else None,
            "mean_api_cost": mean(costs) if len(costs) == len(rows) else None,
            "failure_rate": sum(bool(r.get("failure_category")) for r in rows) / len(rows),
            "failures": dict(
                Counter(r["failure_category"] for r in rows if r.get("failure_category"))
            ),
            "unscorable_trials": len(official) - len(scored),
            "mean_score_denominator": "all scorable attempts including model/protocol failures and timeouts; infrastructure missing scores reported separately",
        }
    return result


def pareto(rows):
    valid = [
        r
        for r in rows
        if all(
            r.get(k) is not None for k in ("official_score", "end_to_end_latency", "total_tokens")
        )
    ]
    return [
        r["trial_id"]
        for r in valid
        if not any(
            q["official_score"] >= r["official_score"]
            and q["end_to_end_latency"] <= r["end_to_end_latency"]
            and q["total_tokens"] <= r["total_tokens"]
            and (q["official_score"], q["end_to_end_latency"], q["total_tokens"])
            != (r["official_score"], r["end_to_end_latency"], r["total_tokens"])
            for q in valid
        )
    ]
