"""Typed tools, stable provider names, deterministic authorization and resource locks."""

import asyncio
import json
import math
import re
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import BaseModel
from pydantic import ValidationError as PydanticError

from lsr.errors import LSRError, NotFound, PermissionDenied, ValidationError


class SideEffect(StrEnum):
    READ_ONLY = "READ_ONLY"
    IDEMPOTENT_WRITE = "IDEMPOTENT_WRITE"
    NON_IDEMPOTENT_WRITE = "NON_IDEMPOTENT_WRITE"


@dataclass(frozen=True)
class ToolContext:
    agent_id: str
    session_id: str
    run_id: str
    call_id: str
    permissions: frozenset[str]
    correlation_id: str = ""
    enforce_active: bool = False
    workspace_id: str = ""


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[ToolContext, Any], Awaitable[Any]]
    permissions: frozenset[str]
    side_effect: SideEffect = SideEffect.READ_ONLY
    concurrency_safe: bool = False
    timeout: float = 60
    releases_capacity: bool = False
    output_model: type[BaseModel] | None = None
    resource_access: dict[str, str] | Callable[[ToolContext, Any], dict[str, str]] | None = None
    control_plane: bool = False

    @property
    def external_name(self) -> str:
        return self.name.replace(".", "_")


class ToolRegistry:
    def __init__(self, max_concurrent: int = 8):
        self.tools: dict[str, ToolDefinition] = {}
        self.names: dict[str, str] = {}
        self.capacity = asyncio.Semaphore(max_concurrent)
        self.write_lock = asyncio.Lock()
        self.control_capacity = asyncio.Semaphore(max_concurrent)
        self.disabled: set[str] = set()
        self.parallel = True
        self.resources = asyncio.Condition()
        self.claims: dict[object, dict[str, str]] = {}
        self.pending_claims: dict[object, dict[str, str]] = {}
        self.active = 0
        self.max_active = 0
        self.observer = None

    def register(self, tool: ToolDefinition) -> None:
        if (
            not isinstance(tool.timeout, (int, float))
            or not math.isfinite(tool.timeout)
            or tool.timeout <= 0
        ):
            raise ValidationError("Tool timeout must be finite and positive")
        if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", tool.external_name) is None:
            raise ValidationError("Tool name must map to a provider-compatible function name")
        if tool.name in self.tools or tool.external_name in self.names:
            raise ValidationError("Duplicate or ambiguous tool name")
        self.tools[tool.name] = tool
        self.names[tool.external_name] = tool.name

    def get(self, name: str) -> ToolDefinition:
        canonical = self.names.get(name, name)
        if canonical not in self.tools or canonical in self.disabled:
            raise NotFound("Tool is not registered")
        return self.tools[canonical]

    def schemas(self, permissions: set[str]) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.external_name,
                    "description": tool.description,
                    "parameters": tool.input_model.model_json_schema(),
                },
            }
            for tool in self.tools.values()
            if tool.permissions <= permissions and tool.name not in self.disabled
        ]

    @asynccontextmanager
    async def access(self, tool, ctx, args):
        access = tool.resource_access
        claims = access(ctx, args) if callable(access) else access
        if claims is None:
            claims = {"*": "read" if tool.side_effect == SideEffect.READ_ONLY else "write"}
        if not tool.concurrency_safe and not tool.releases_capacity:
            claims = {**claims, "*": "write"}
        if any(mode not in {"read", "write"} for mode in claims.values()):
            raise ValidationError("Invalid resource access declaration")

        def conflicts(other):
            return any(
                (
                    key == "*"
                    or peer == "*"
                    or key == peer
                    or key.startswith(peer.rstrip("/") + "/")
                    or peer.startswith(key.rstrip("/") + "/")
                )
                and (mode == "write" or peer_mode == "write")
                for key, mode in claims.items()
                for peer, peer_mode in other.items()
            )

        token = object()
        async with self.resources:
            self.pending_claims[token] = claims
            self.resources.notify_all()

            def available():
                if any(conflicts(c) for c in self.claims.values()):
                    return False
                for earlier, access in self.pending_claims.items():
                    if earlier is token:
                        break
                    if conflicts(access):
                        return False
                return True

            try:
                await self.resources.wait_for(available)
                self.claims[token] = claims
            finally:
                self.pending_claims.pop(token, None)
                self.resources.notify_all()
        try:
            yield
        finally:
            async with self.resources:
                self.claims.pop(token, None)
                self.resources.notify_all()

    async def execute(self, name: str, arguments: dict | str, ctx: ToolContext) -> dict:
        try:
            tool = self.get(name)
            if not tool.permissions <= ctx.permissions:
                raise PermissionDenied("Tool permission denied")
            try:

                def reject_constant(value):
                    raise ValueError("Non-finite JSON number")

                values = (
                    json.loads(arguments, parse_constant=reject_constant)
                    if isinstance(arguments, str)
                    else arguments
                )
                args = tool.input_model.model_validate(values)
            except PydanticError as exc:
                # Report constraint kinds and numeric limits, never submitted values,
                # arbitrary dictionary keys, or exception text from user validators.
                details = []
                for error in exc.errors(include_input=False, include_url=False):
                    detail = error["type"]
                    for key, value in error.get("ctx", {}).items():
                        if (
                            key in {"max_length", "min_length", "le", "ge", "lt", "gt"}
                            and type(value) in {int, float}
                            and math.isfinite(value)
                        ):
                            detail += f"; {key}={value}"
                    if detail not in details:
                        details.append(detail)
                raise ValidationError(
                    "Tool arguments do not match the input schema ("
                    + "; ".join(details[:3])
                    + "). Check the schema constraints."
                ) from exc
            except (ValueError, TypeError) as exc:
                raise ValidationError("Tool arguments do not match the input schema") from exc

            async def invoke() -> Any:
                async with asyncio.timeout(tool.timeout):
                    return await tool.handler(ctx, args)

            if tool.releases_capacity:
                # Waiting is a continuation, not a bounded active tool execution.
                data = await tool.handler(ctx, args)
            else:
                # Resource contention does not occupy an I/O execution permit.
                async with self.access(tool, ctx, args):
                    async with self.control_capacity if tool.control_plane else self.capacity:
                        self.active += 1
                        self.max_active = max(self.max_active, self.active)
                        try:
                            if self.observer:
                                await self.observer("tool.execution.started", ctx, tool)
                            data = await invoke()
                        finally:
                            try:
                                if self.observer:
                                    await self.observer("tool.execution.completed", ctx, tool)
                            finally:
                                self.active -= 1
            if tool.output_model is not None:
                tool.output_model.model_validate(data)
            return {"ok": True, "data": data}
        except LSRError as exc:
            return {"ok": False, "error": {"code": exc.code, "message": str(exc)}}
        except TimeoutError:
            return {"ok": False, "error": {"code": "tool_timeout", "message": "Tool timed out"}}
        except Exception:
            return {
                "ok": False,
                "error": {
                    "code": "tool_execution_error",
                    "message": "Tool failed; inspect execution events",
                },
            }
