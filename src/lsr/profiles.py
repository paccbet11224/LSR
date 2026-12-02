"""Reproducible mechanism profiles. Safety limits are independent of optimizations."""

from typing import Literal

from lsr.models import Record

Profile = Literal[
    "single_sequential", "single_parallel_tools", "multi_sequential", "lsr_v1", "lsr_v2"
]


class Features(Record):
    batch_spawn: bool = True
    eager_dispatch: bool = True
    dependency_dispatch: bool = True
    parallel_tool_calls: bool = True
    parallel_sessions: bool = True
    rate_limit_aware: bool = True
    parallelism_skill: bool = True
    direct_session_collaboration: bool = True
    priority_scheduling: bool = True
    delegation: bool = True
    compact_delegation: bool = True


def features(profile: Profile, overrides: dict[str, bool] | None = None) -> Features:
    values = Features()
    if profile != "lsr_v2":
        values = Features(
            batch_spawn=False,
            dependency_dispatch=False,
            rate_limit_aware=False,
            parallelism_skill=False,
            priority_scheduling=False,
            compact_delegation=False,
        )
    if profile in {"single_sequential", "single_parallel_tools"}:
        values.delegation = False
        values.parallel_sessions = False
    if profile in {"single_sequential", "multi_sequential"}:
        values.parallel_sessions = False
    if profile == "single_sequential":
        values.parallel_tool_calls = False
    return Features.model_validate({**values.model_dump(), **(overrides or {})})
