"""Explicit final-output contracts; normalization never invents or edits factual fields."""

import json

from lsr.errors import InvalidOutput


def json_object(text: str) -> str:
    def reject(*args):
        raise ValueError("Invalid JSON value")

    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Duplicate JSON key")
            value[key] = item
        return value

    def parse(value):
        return json.loads(value, object_pairs_hook=unique, parse_constant=reject)

    def contains_object(value):
        return (
            isinstance(value, dict)
            or isinstance(value, list)
            and any(contains_object(item) for item in value)
        )

    try:
        stripped = text.strip()
        try:
            value = parse(stripped)
        except ValueError:
            # Extract one complete object, allowing primitive arrays in explanatory
            # prose. Never salvage nested data or choose among competing answers.
            objects, cursor = [], 0
            while cursor < len(stripped):
                starts = [
                    p for p in (stripped.find("{", cursor), stripped.find("[", cursor)) if p >= 0
                ]
                if not starts:
                    break
                start, stack, quoted, escaped, end = min(starts), [], False, False, None
                for index in range(start, len(stripped)):
                    char = stripped[index]
                    if quoted:
                        if escaped:
                            escaped = False
                        elif char == "\\":
                            escaped = True
                        elif char == '"':
                            quoted = False
                    elif char == '"':
                        quoted = True
                    elif char in "{[":
                        stack.append(char)
                    elif char in "}]":
                        if not stack or stack.pop() != {"}": "{", "]": "["}[char]:
                            raise ValueError("Unbalanced JSON") from None
                        if not stack:
                            end = index + 1
                            break
                if end is None:
                    raise ValueError("Incomplete JSON") from None
                candidate = parse(stripped[start:end])
                if isinstance(candidate, dict):
                    objects.append(candidate)
                elif contains_object(candidate):
                    # An array of candidate objects is not a unique object answer.
                    raise ValueError("Array of candidate objects") from None
                cursor = end
            if len(objects) != 1:
                raise ValueError("Missing or ambiguous JSON object") from None
            value = objects[0]
        if not isinstance(value, dict):
            raise ValueError("Expected JSON object")
        result = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        result.encode("utf-8")
        return result
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise InvalidOutput("Final response must contain one valid JSON object") from exc
