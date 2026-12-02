import json

import pytest

from lsr import AgentRuntime
from lsr.errors import InvalidOutput
from lsr.models import LLMResponse, ToolCall, Usage
from lsr.output import json_object
from lsr.providers.mock import MockProvider


@pytest.mark.parametrize(
    "text",
    [
        '{"answer":372}',
        '  {"answer": 372}  ',
        '```json\n{"answer":372}\n```',
        'Calculation complete.\n{"answer":372}\nDone.',
        'Flags: ["duplicate:a","invalid:b"]\n```json\n{"answer":372}\n```',
        '{"answer":372}\nReference indexes: [1,2]',
        '{"nested":{"escaped":"a}\\"b"},"answer":372}',
    ],
)
def test_json_normalization_preserves_object_values(text):
    result = json.loads(json_object(text))
    assert result["answer"] == 372
    if "nested" in text:
        assert result["nested"]["escaped"] == 'a}"b'


@pytest.mark.parametrize(
    "text",
    [
        "",
        "no result",
        "[]",
        '[{"answer":372}]',
        '{"answer":1}{"answer":2}',
        '{"answer":1} or {"answer":2}',
        '{"answer":1,"answer":2}',
        '{"a":{"x":1,"x":2}}',
        '{"answer":NaN}',
        '{"answer":Infinity}',
        '{"answer":1e999}',
        '{"answer":372',
        '{"broken":{"answer":372}',
        '{"broken":invalid,"nested":{"answer":372}}',
        '{"broken":[}',
        'Candidates: [{"answer":1}]\n{"answer":372}',
        'Candidates: [[{"answer":1}]]\n{"answer":372}',
        '"{\\"answer\\":372}"',
    ],
)
def test_invalid_or_ambiguous_json_is_rejected(text):
    with pytest.raises(InvalidOutput):
        json_object(text)


async def test_json_contract_keeps_native_tools_and_raw_answer_without_an_extra_model_call(
    settings,
):
    settings.runtime.final_output_format = "json_object"
    raw = 'Answer computed.\n```json\n{"answer":372}\n```'
    provider = MockProvider(
        [
            LLMResponse(tool_calls=[ToolCall(name="file_exists", arguments={"path": "missing"})]),
            LLMResponse(content=raw),
        ]
    )
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("JSON output")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
        final = await app.store.run(run.id)
        assert final.status == "SUCCEEDED" and json.loads(final.result) == {"answer": 372}
        assert final.usage.llm_calls == 2 and final.usage.tool_calls == 1
        messages = await app.store.query(
            "SELECT data FROM messages WHERE run_id=? AND role='assistant' ORDER BY position",
            (run.id,),
        )
        assert json.loads(messages[-1]["data"])["content"] == raw
        assert len(await app.store.query("SELECT * FROM events WHERE type='output.validated'")) == 1


async def test_invalid_json_preserves_usage_and_fails_instead_of_returning_a_nested_guess(settings):
    settings.runtime.final_output_format = "json_object"
    raw = '{"broken":bad,"nested":{"answer":372}}'
    provider = MockProvider(
        [LLMResponse(content=raw, usage=Usage(input_tokens=6, output_tokens=3, total_tokens=9))]
    )
    async with AgentRuntime(settings, provider=provider) as app:
        session = await app.create_session("JSON output")
        run = await app.send(session.id, "go")
        await app.wait([run.id], timeout=2)
        final = await app.store.run(run.id)
        assert final.status == "FAILED" and final.error["code"] == "invalid_output"
        assert final.usage.total_tokens == 9 and final.result == ""
        messages = await app.store.query(
            "SELECT data FROM messages WHERE run_id=? AND role='assistant'", (run.id,)
        )
        assert json.loads(messages[-1]["data"])["content"] == raw
