"""Chat Completions transport with bounded transient retries and no tool replay."""

import asyncio
import json
import os
import random
from email.utils import parsedate_to_datetime

import httpx

from lsr.config import LLMConfig
from lsr.errors import ProviderError
from lsr.models import LLMRequest, LLMResponse, ToolCall, Usage, now


def public_error_code(response: httpx.Response) -> str | None:
    """Only allow known diagnostic labels; never return raw provider error text."""
    allowed = {
        "INSUFFICIENT_BALANCE",
        "insufficient_quota",
        "invalid_api_key",
        "model_not_found",
        "GROUP_NOT_ALLOWED",
        "MODEL_NOT_ALLOWED",
    }
    try:
        data = response.json()
        error = data.get("error")
        value = error.get("code") if isinstance(error, dict) else data.get("code")
        return value if isinstance(value, str) and value in allowed else None
    except (ValueError, AttributeError, TypeError):
        return None


class OpenAICompatibleProvider:
    def __init__(self, config: LLMConfig, *, client: httpx.AsyncClient | None = None):
        key = os.environ.get(config.api_key_env)
        if not key:
            raise ProviderError(f"Set {config.api_key_env} for real provider mode")
        self.config = config
        self.client = client or httpx.AsyncClient(
            base_url=config.base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {key}"},
            timeout=config.timeout,
        )
        self.retry_count = 0
        self.admit_attempt = None
        self.release_attempt = None

    async def generate(self, request: LLMRequest) -> LLMResponse:
        body = {
            "model": request.model,
            "messages": request.messages,
            self.config.output_token_parameter: request.max_output_tokens,
        }
        if request.tools:
            body["tools"] = request.tools
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if self.config.response_format is not None:
            body["response_format"] = {"type": self.config.response_format}
        for attempt in range(self.config.max_retries + 1):
            if attempt and self.admit_attempt:
                await self.admit_attempt(request)
            delay = min(8.0, 0.25 * 2**attempt) + random.uniform(0, 0.1)
            try:
                response = await self.client.post(
                    "chat/completions", json=body, timeout=request.timeout
                )
                if response.status_code in {408, 409, 429, 500, 502, 503, 504}:
                    if attempt == self.config.max_retries:
                        raise ProviderError(
                            f"Transient HTTP {response.status_code}; retries exhausted",
                            status_code=response.status_code,
                            provider_code=public_error_code(response),
                        )
                    retry_after = response.headers.get("retry-after")
                    if retry_after:
                        try:
                            delay = max(0, float(retry_after))
                        except ValueError:
                            try:
                                delay = max(
                                    0, parsedate_to_datetime(retry_after).timestamp() - now()
                                )
                            except (ValueError, TypeError):
                                pass
                    # Never retry sooner than requested; a run's deadline can cancel the wait.
                elif response.is_error:
                    raise ProviderError(
                        f"Provider rejected request: HTTP {response.status_code}",
                        status_code=response.status_code,
                        provider_code=public_error_code(response),
                    )
                else:
                    try:
                        data = response.json()
                        choice = data["choices"][0]
                        msg = choice["message"]
                        usage = data.get("usage")
                        return LLMResponse(
                            content=msg.get("content") or "",
                            tool_calls=[
                                ToolCall(
                                    id=c["id"],
                                    name=c["function"]["name"],
                                    arguments=c["function"]["arguments"],
                                )
                                for c in (msg.get("tool_calls") or [])
                            ],
                            usage=Usage(
                                input_tokens=usage["prompt_tokens"],
                                output_tokens=usage["completion_tokens"],
                                total_tokens=usage["total_tokens"],
                                cached_tokens=(usage.get("prompt_tokens_details") or {}).get(
                                    "cached_tokens", usage.get("prompt_cache_hit_tokens", 0)
                                ),
                            )
                            if usage
                            else None,
                            finish_reason=choice.get("finish_reason", "stop"),
                            provider_metadata={
                                "request_id": response.headers.get("x-request-id"),
                                "served_model": data.get("model"),
                            },
                        )
                    except (ValueError, KeyError, IndexError, TypeError) as exc:
                        raise ProviderError("Invalid provider response schema") from exc
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt == self.config.max_retries:
                    raise ProviderError("Provider transport failed; retries exhausted") from exc
            self.retry_count += 1
            if self.release_attempt:
                self.release_attempt(request)
            await asyncio.sleep(delay)
        raise ProviderError("Provider retries exhausted")

    async def close(self) -> None:
        await self.client.aclose()


def tool_message(call: ToolCall) -> dict:
    return {
        "id": call.id,
        "type": "function",
        "function": {
            "name": call.name,
            "arguments": call.arguments
            if isinstance(call.arguments, str)
            else json.dumps(call.arguments, ensure_ascii=False),
        },
    }
