"""Parse the real upstream result; preserve the original grade, including partial credit."""

import math

from .common import read_json


def parse_result(path):
    data = read_json(path)
    score = data.get("outcome_score")
    if score is not None and (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
        or not 0 <= score <= 1
    ):
        raise ValueError("Invalid official outcome_score")
    oracle = data.get("oracle", {})
    return {
        "official_score": score,
        "score_components": oracle.get("checks"),
        "safety_gate_results": {
            "failed_gates": oracle.get("failed_gates"),
            "failed_contract_gates": oracle.get("failed_contract_gates"),
        },
        "full_credit": score >= 1 - 1e-9 if score is not None else None,
        "official_task_success": data.get("task_success"),
        "threshold_success": score >= 0.8 if score is not None else None,
        "terminal_status": data.get("status"),
        "error_summary": data.get("error"),
        "raw": data,
    }
