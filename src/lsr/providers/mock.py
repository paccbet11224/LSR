"""Deterministic scripted decisions. This simulates model output, not intelligence."""

import asyncio
import inspect
import json
from collections import defaultdict, deque
from collections.abc import Callable, Sequence

from lsr.models import LLMRequest, LLMResponse, ToolCall, Usage


class MockProvider:
    def __init__(
        self,
        responses: Sequence[LLMResponse | Exception] = (),
        *,
        responder: Callable | None = None,
        delay: float = 0,
    ):
        self.responses = deque(responses)
        self.responder = responder
        self.delay = delay
        self.requests: list[LLMRequest] = []
        self.active = 0
        self.max_active = 0
        self.indices: dict[str, int] = defaultdict(int)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            if self.responder:
                response = self.responder(request)
                if inspect.isawaitable(response):
                    response = await response
            elif self.responses:
                response = self.responses.popleft()
            else:
                response = self.demo(request)
            if isinstance(response, Exception):
                raise response
            if response.usage is None:
                count = max(
                    1,
                    len(json.dumps([request.messages, request.tools], ensure_ascii=False).encode())
                    // 3,
                )
                output = max(1, len(response.model_dump_json().encode()) // 3)
                response.usage = Usage(
                    input_tokens=count,
                    output_tokens=output,
                    total_tokens=count + output,
                    estimated=True,
                )
            return response
        finally:
            self.active -= 1

    def demo(self, request: LLMRequest) -> LLMResponse:
        """An explicit demo trace triggered by /demo text; no production intent router."""
        current = next(
            (m.get("content", "") for m in reversed(request.messages) if m["role"] == "user"), ""
        )
        last_input = max(
            (i for i, m in enumerate(request.messages) if m["role"] == "user"), default=0
        )
        trajectory = request.messages[last_input:]
        tool_results = [json.loads(m["content"]) for m in trajectory if m["role"] == "tool"]
        names = [c["function"]["name"] for m in trajectory for c in m.get("tool_calls", [])]
        if current == "DEMO_PARALLEL":
            errors = [r["error"]["code"] for r in tool_results if not r.get("ok")]
            if errors:
                return LLMResponse(
                    content="[Mock] 编排未全部完成，工具调用失败：" + ", ".join(errors)
                )
            waits = [r["data"] for r in tool_results if "completed_runs" in r.get("data", {})]
            if any(w["failed_runs"] or w["cancelled_runs"] or w["pending_runs"] for w in waits):
                return LLMResponse(content="[Mock] 子任务未全部成功，请检查 Run 状态后修正。")
            if "session_spawn" not in names:
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            name="session_spawn",
                            arguments={
                                "title": f"Research {name}",
                                "objective": f"DEMO_RESEARCH_{name}",
                                "kind": "child",
                                "start": True,
                            },
                        )
                        for name in ("SQLite", "asyncio", "Skills")
                    ]
                )
            if "session_wait" not in names:
                ids = [
                    r["data"]["run_id"]
                    for r in tool_results
                    if r.get("ok") and "run_id" in r.get("data", {})
                ]
                return LLMResponse(
                    tool_calls=[
                        ToolCall(name="session_wait", arguments={"run_ids": ids, "mode": "all"})
                    ]
                )
            if "artifact_read" not in names:
                refs = [
                    ref
                    for r in tool_results
                    if r.get("ok")
                    for run in r.get("data", {}).get("completed_runs", [])
                    for ref in run["artifact_refs"]
                ]
                if refs:
                    return LLMResponse(
                        tool_calls=[
                            ToolCall(name="artifact_read", arguments={"artifact_id": ref})
                            for ref in refs
                        ]
                    )
            return LLMResponse(
                content="Mock 综合报告：SQLite 持久化；asyncio 并发；Skills 按需指导。"
            )
        if current.startswith("DEMO_RESEARCH_"):
            topic = current.removeprefix("DEMO_RESEARCH_")
            if "artifact_write" not in names:
                return LLMResponse(
                    tool_calls=[
                        ToolCall(
                            name="artifact_write",
                            arguments={
                                "name": topic + ".txt",
                                "content": f"Mock research: {topic}",
                                "media_type": "text/plain",
                            },
                        )
                    ]
                )
            return LLMResponse(content=f"Research complete: {topic}")
        return LLMResponse(content=f"[Mock，仅验证运行机制] 已收到：{current}")

    async def close(self) -> None:
        return None
