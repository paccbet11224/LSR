"""Use actual runtime feature profiles, without inventing historical behavior."""

from lsr.profiles import features

PROFILES = ("single_sequential", "single_parallel_tools", "multi_sequential", "lsr_v1", "lsr_v2")
SESSION_PROFILES = ("single_session", "multi_session")
SESSION_OVERRIDES = {
    "single_session": {"delegation": False, "parallel_sessions": False},
    "multi_session": {},
}
ABLATIONS = {
    "E0": {},
    "E1": {"batch_spawn": False},
    "E2": {"dependency_dispatch": False},
    "E3": {"parallelism_skill": False},
    "E4": {"parallel_tool_calls": False},
    "E5": {"parallel_sessions": False},
    "E6": {"direct_session_collaboration": False},
    "E7": {"priority_scheduling": False},
}


def resolve(name):
    if name not in PROFILES and name not in ABLATIONS and name not in SESSION_PROFILES:
        raise ValueError(f"Unknown profile: {name}")
    base = name if name in PROFILES else "lsr_v2"
    flags = dict(SESSION_OVERRIDES.get(name, ABLATIONS.get(name, {})))
    return {
        "profile": base,
        "feature_flags": flags,
        "features": features(base, flags).model_dump(),
        "baseline_kind": "V1-compatible current runtime; not historical 0.1.2"
        if base == "lsr_v1"
        else "current runtime",
        "tool_schema_changes": [
            "batch_spawn",
            "delegation",
            "direct_session_collaboration",
            "dependency_dispatch",
        ],
        "skills_may_change": True,
    }
