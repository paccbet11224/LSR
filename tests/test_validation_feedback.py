import json

from pydantic import Field

from lsr.models import Record
from lsr.tools.registry import ToolContext, ToolDefinition, ToolRegistry


async def test_validation_feedback_reports_limits_without_echoing_sensitive_input():
    class Limited(Record):
        text: str = Field(max_length=4)

    async def never(ctx, args):
        raise AssertionError("Invalid tool arguments must not execute")

    registry = ToolRegistry()
    registry.register(ToolDefinition("test.limited", "test", Limited, never, frozenset()))
    private = "PRIVATE_ARGUMENT_DO_NOT_ECHO"
    result = await registry.execute(
        "test.limited", {"text": private}, ToolContext("a", "s", "r", "c", frozenset())
    )
    assert result["error"]["code"] == "invalid_arguments"
    assert "max_length=4" in result["error"]["message"]
    assert private not in json.dumps(result)
