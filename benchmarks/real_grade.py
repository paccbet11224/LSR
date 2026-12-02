"""Separate factual correctness from strict output formatting without more model calls."""

import json

from .real_cases import parse_result, score


def factual_grade(scenario, text, data):
    stripped = text.strip()
    try:
        parse_result(stripped)
        accepted_format = True
    except (ValueError, IndexError):
        accepted_format = False
    try:
        value = json.loads(stripped)
        strict = True
    except ValueError:
        strict = False
        decoder, found, index = json.JSONDecoder(), [], 0
        while index < len(stripped):
            start = stripped.find("{", index)
            if start < 0:
                break
            try:
                candidate, consumed = decoder.raw_decode(stripped[start:])
            except ValueError:
                index = start + 1
            else:
                found.append(candidate)
                index = start + consumed
        if len(found) != 1:
            return {"parseable": False, "strict_json": False, "score": 0.0, "correct": False}
        value = found[0]
    result = score(scenario, json.dumps(value), data)
    facts = {key: value for key, value in result["checks"].items() if key != "json"}
    return {
        "parseable": True,
        "strict_json": strict,
        "accepted_format": accepted_format,
        **result,
        "score": sum(facts.values()) / len(facts) if facts else 0.0,
    }
