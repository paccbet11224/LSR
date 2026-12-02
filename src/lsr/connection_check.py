"""Bounded real protocol probes. No runtime tools, files, sessions or benchmarks execute."""

import asyncio
import json
import secrets
import time
from collections.abc import Callable
from datetime import UTC, datetime

from lsr.config import Settings
from lsr.errors import ProviderError
from lsr.models import LLMRequest, Record
from lsr.providers import LLMProvider
from lsr.providers.openai_compatible import OpenAICompatibleProvider, tool_message


class ConnectionReport(Record):
    success: bool
    stage: str
    message: str
    timestamp: str
    calls: int = 0
    duration_seconds: float = 0
    input_tokens: int = 0
    output_tokens: int = 0
    usage_estimated: bool = False
    status_code: int | None = None
    provider_code: str | None = None


def diagnosis(error: ProviderError) -> str:
    if error.status_code == 401:
        return "认证失败（401）：请重新复制 API 密钥，确认密钥未被删除。"
    if error.status_code == 403:
        if error.provider_code in {"INSUFFICIENT_BALANCE", "insufficient_quota"}:
            return "余额不足（403）：请在服务面板查看余额，联系管理员充值或使用兑换码。"
        return "访问被拒绝（403）：按用户指南检查余额、密钥分组及模型授权，必要时联系管理员。"
    if error.status_code == 404:
        return (
            "地址或模型不存在（404）：检查 API 根地址和模型 ID。地址会自动追加 /chat/completions。"
        )
    if error.status_code == 429:
        return "请求限流（429）：请稍后重试，或联系管理员检查并发额度。"
    if error.status_code in {400, 422}:
        return "服务拒绝请求参数：请检查模型是否支持 tools，以及 max_tokens/max_completion_tokens 设置。"
    if error.status_code:
        return f"服务请求失败（HTTP {error.status_code}），未启动运行时。"
    return "网络、超时或响应协议异常：请检查服务地址、网络/代理和服务状态。"


async def verify_connection(
    settings: Settings,
    *,
    provider_factory: Callable[..., LLMProvider] = OpenAICompatibleProvider,
    progress: Callable[[str], None] | None = None,
) -> ConnectionReport:
    started = time.perf_counter()
    timestamp = datetime.now(UTC).isoformat()
    stage, calls, input_tokens, output_tokens = "chat", 0, 0, 0
    estimated = False
    usage_calls = 0
    provider = None
    json_mode = settings.llm.response_format == "json_object"
    config = settings.llm.model_copy(
        update={"max_retries": 0, "timeout": min(settings.llm.timeout, 45)}
    )

    async def generate(messages, tools=None):
        nonlocal calls, input_tokens, output_tokens, estimated, usage_calls
        calls += 1
        response = await provider.generate(
            LLMRequest(
                model=config.model,
                messages=messages,
                tools=tools or [],
                max_output_tokens=512,
                timeout=config.timeout,
            )
        )
        if response.usage:
            usage_calls += 1
            input_tokens += response.usage.input_tokens
            output_tokens += response.usage.output_tokens
            estimated = estimated or response.usage.estimated
        else:
            estimated = True
        return response

    def report(success: bool, message: str, error: ProviderError | None = None):
        return ConnectionReport(
            success=success,
            stage=stage,
            message=message,
            timestamp=timestamp,
            calls=calls,
            duration_seconds=time.perf_counter() - started,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            usage_estimated=estimated or calls != usage_calls,
            status_code=error.status_code if error else None,
            provider_code=error.provider_code if error else None,
        )

    def marker_matches(content: str, marker: str) -> bool:
        if not json_mode:
            return marker in content
        try:
            return json.loads(content) == {"status": marker}
        except ValueError:
            return False

    try:
        provider = provider_factory(config)
        async with asyncio.timeout(120):
            if progress:
                progress("[1/3] 验证认证、模型和基础对话……")
            response = await generate(
                [
                    {
                        "role": "user",
                        "content": (
                            'Reply only the JSON object {"status":"LSR_CONNECTION_OK"}. Do not call tools.'
                            if json_mode
                            else "Only reply LSR_CONNECTION_OK. Do not call tools."
                        ),
                    }
                ]
            )
            if (
                response.tool_calls
                or not marker_matches(response.content, "LSR_CONNECTION_OK")
                or response.finish_reason != "stop"
            ):
                return report(
                    False, "基础对话未返回完整验证标记；请检查模型、输出预算或服务响应格式。"
                )
            stage = "tool_call"
            if progress:
                progress("[2/3] 验证结构化工具调用（只读检测，不操作文件）……")
            nonce = secrets.token_hex(12)
            tools = [
                {
                    "type": "function",
                    "function": {
                        "name": "lsr_connection_probe",
                        "description": "Return the supplied nonce for a harmless connectivity test.",
                        "parameters": {
                            "type": "object",
                            "properties": {"nonce": {"type": "string", "enum": [nonce]}},
                            "required": ["nonce"],
                            "additionalProperties": False,
                        },
                    },
                }
            ]
            messages = [
                {
                    "role": "user",
                    "content": f"Call lsr_connection_probe with nonce={nonce}. Do not answer in prose. After the tool reply, "
                    + (
                        'return only the JSON object {"status":"LSR_TOOL_OK"}.'
                        if json_mode
                        else "only say LSR_TOOL_OK."
                    ),
                }
            ]
            response = await generate(messages, tools)
            if (
                len(response.tool_calls) != 1
                or response.tool_calls[0].name != "lsr_connection_probe"
            ):
                return report(
                    False,
                    "基础对话可用，但模型没有正确返回结构化 tool_calls；LSR 真实模式暂不启动。",
                )
            call = response.tool_calls[0]
            try:
                arguments = (
                    json.loads(call.arguments)
                    if isinstance(call.arguments, str)
                    else call.arguments
                )
            except (ValueError, TypeError):
                return report(False, "工具参数不是合法 JSON，未启动运行时。")
            if arguments != {"nonce": nonce}:
                return report(False, "工具调用参数未通过校验，未启动运行时。")
            stage = "tool_result"
            if progress:
                progress("[3/3] 验证工具结果回传和最终回答……")
            messages.extend(
                [
                    {
                        "role": "assistant",
                        "content": response.content or None,
                        "tool_calls": [tool_message(call)],
                    },
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": json.dumps({"nonce": nonce, "status": "ok"}),
                    },
                ]
            )
            final = await generate(messages, tools)
            if (
                final.tool_calls
                or not marker_matches(final.content, "LSR_TOOL_OK")
                or final.finish_reason != "stop"
            ):
                return report(False, "工具结果回传后未获得完整最终回答，未启动运行时。")
            return report(True, "真实接口验证通过：基础对话、工具调用和结果回传均正常。")
    except ProviderError as exc:
        return report(False, diagnosis(exc), exc)
    except TimeoutError:
        return report(False, "接口验证超时（总上限 120 秒），未启动运行时。")
    except Exception:
        return report(False, "接口验证发生网络或协议错误，未启动运行时。")
    finally:
        if provider is not None:
            await provider.close()
