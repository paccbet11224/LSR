"""Scripted model decisions for six matched, scored benchmark scenarios."""

import asyncio
import json

from pydantic import Field

from lsr.models import LLMResponse, Record, ToolCall
from lsr.tools.registry import SideEffect, ToolDefinition

SCENARIOS = [
    "simple-direct",
    "independent-research",
    "dependent-multistep",
    "context-heavy",
    "intent-routing",
    "failure-recovery",
]

REAL_PROMPTS = {
    "simple-direct": "What is 2+2? Return only the integer.",
    "independent-research": "Use bench.work to obtain the squares of 1, 2 and 3. "
    "Return only the integer sum, without prose.",
    "dependent-multistep": "Start x=1. Three times in order: set v=min(10,x+1), "
    "call bench.work(value=v), then set x to its answer. "
    "Return only final x, without prose.",
    "context-heavy": "Call bench.work with heavy=true for each of values 1,2,3. "
    "Inspect the evidence, then return only the sum of answers, without prose.",
    "intent-routing": "Find the existing BENCH_EXISTING session, send it 'Continue existing work', "
    "wait for that specific Run, then return only its numeric result. Reuse it.",
    "failure-recovery": "Call bench.work with value=2. After it completes, return only its numeric answer.",
}


class Work(Record):
    value: int = Field(ge=1, le=10)
    heavy: bool = False


def invoke(tool_name, **arguments):
    return LLMResponse(tool_calls=[ToolCall(name=tool_name, arguments=arguments)])


def records(request):
    last_user = max(i for i, m in enumerate(request.messages) if m["role"] == "user")
    return [json.loads(m["content"]) for m in request.messages[last_user:] if m["role"] == "tool"]


class Scenario:
    def __init__(self, name: str, strategy: str, delay: float):
        self.name = name
        self.strategy = strategy
        self.delay = delay
        self.tool_entered = asyncio.Event()
        self.recovered = False

    def register(self, app):
        async def work(ctx, args):
            self.tool_entered.set()
            if self.name == "failure-recovery" and not self.recovered:
                await asyncio.Event().wait()
            await asyncio.sleep(self.delay)
            return {
                "value": args.value,
                "answer": args.value**2,
                "source": "deterministic-fixture",
                "evidence": "x" * (2000 if args.heavy else 0),
            }

        app.registry.register(
            ToolDefinition(
                "bench.work",
                "Compute the fixture square",
                Work,
                work,
                frozenset(),
                SideEffect.READ_ONLY,
                True,
            )
        )

    def respond(self, request):
        objective = request.metadata["objective"]
        values = records(request)
        if self.name == "simple-direct":
            return LLMResponse(content="4")
        if objective.startswith("BENCH_CHILD_"):
            index = int(objective.removeprefix("BENCH_CHILD_"))
            if not values:
                return invoke("bench_work", value=index, heavy=self.name == "context-heavy")
            if len(values) == 1:
                return invoke(
                    "artifact_write",
                    name=f"{index}.json",
                    media_type="application/json",
                    content={"answer": values[0]["data"]["answer"]},
                )
            return LLMResponse(content=str(index**2))
        if self.name == "dependent-multistep":
            # Strong dependencies stay sequential under either strategy.
            count = len(values)
            if count < 3:
                previous = values[-1]["data"]["answer"] if values else 1
                return invoke("bench_work", value=min(10, previous + 1))
            return LLMResponse(content=str(values[-1]["data"]["answer"]))
        if self.name in {"intent-routing", "failure-recovery"}:
            # A labeled routing fixture asks the model to reuse an existing session.
            if objective == "BENCH_EXISTING":
                if not values:
                    return invoke("bench_work", value=2)
                return LLMResponse(content=str(values[-1]["data"]["answer"]))
            if self.name == "intent-routing" and self.strategy == "parallel":
                if not values:
                    return invoke("session_list", query="BENCH_EXISTING")
                if len(values) == 1:
                    sid = values[0]["data"]["sessions"][0]["session_id"]
                    return invoke("session_send", session_id=sid, message="Continue existing work")
                if len(values) == 2:
                    return invoke("session_wait", run_ids=[values[1]["data"]["run_id"]])
                return LLMResponse(
                    content=values[-1]["data"]["completed_runs"][0]["result_summary"]
                )
            if not values:
                return invoke("bench_work", value=2)
            return LLMResponse(content=str(values[-1]["data"]["answer"]))
        if self.strategy == "sequential":
            if len(values) < 3:
                return invoke(
                    "bench_work", value=len(values) + 1, heavy=self.name == "context-heavy"
                )
            return LLMResponse(content=str(sum(v["data"]["answer"] for v in values)))
        names = [c["function"]["name"] for m in request.messages for c in m.get("tool_calls", [])]
        if "session_spawn" not in names:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="session_spawn",
                        arguments={
                            "title": f"Fixture {i}",
                            "objective": f"BENCH_CHILD_{i}",
                            "budget": {
                                "max_steps": 10,
                                "max_llm_calls": 10,
                                "max_tool_calls": 10,
                                "max_input_tokens": 50000,
                                "max_output_tokens": 4000,
                                "max_total_tokens": 54000,
                                "max_child_sessions": 0,
                                "timeout_seconds": 300,
                            },
                        },
                    )
                    for i in [1, 2, 3]
                ]
            )
        if "session_wait" not in names:
            return invoke(
                "session_wait",
                run_ids=[
                    v["data"]["run_id"]
                    for v in values
                    if v.get("ok") and "run_id" in v.get("data", {})
                ],
            )
        if "artifact_read" not in names:
            refs = [
                ref
                for v in values
                if v.get("ok")
                for run in v.get("data", {}).get("completed_runs", [])
                for ref in run["artifact_refs"]
            ]
            return LLMResponse(
                tool_calls=[
                    ToolCall(name="artifact_read", arguments={"artifact_id": ref}) for ref in refs
                ]
            )
        answers = [
            json.loads(v["data"]["content"])["answer"]
            for v in values
            if v.get("ok") and "content" in v.get("data", {})
        ]
        return LLMResponse(content=str(sum(answers)))

    @property
    def expected(self):
        return {
            "simple-direct": "4",
            "dependent-multistep": "100",
            "intent-routing": "4",
            "failure-recovery": "4",
        }.get(self.name, "14")
