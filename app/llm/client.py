from __future__ import annotations

import json
import logging
import re

import httpx
from pydantic import BaseModel
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from app.config import settings
from app.errors import LLMRequestError, LLMJsonParseError

logger = logging.getLogger(__name__)

_JSON_BLOCK_PATTERN = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```")


class OpenAICompatibleClient:
    """Generic OpenAI-protocol compatible LLM client.

    Works with any service that exposes POST /v1/chat/completions.
    Does NOT hardcode any specific vendor name.
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._base_url = (base_url or settings.llm_base_url).rstrip("/")
        self._api_key = api_key or settings.llm_api_key
        self._model = model or settings.llm_model
        self._timeout = timeout_seconds or settings.llm_timeout_seconds
        self._max_retries = max_retries or settings.llm_max_retries
        self._last_usage: dict[str, int] | None = None
        self._total_usage: dict[str, int] = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }

    async def _chat_impl(
        self,
        messages: list[dict],
        temperature: float,
        max_tokens: int | None,
    ) -> str:
        """Core HTTP call for tenacity decoration.

        Extracted from chat() so tenacity retries only the network
        operation, not parameter assembly. Auth errors (401/403) are
        NOT retried — they raise LLMRequestError immediately.
        """
        payload: dict[str, object] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        url = f"{self._base_url}/chat/completions"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(url, json=payload, headers=headers)
            if response.status_code in (401, 403):
                raise LLMRequestError(
                    f"Authentication failed: {response.status_code}"
                )
            response.raise_for_status()
            data = response.json()
            usage = data.get("usage", {})
            if usage:
                self._last_usage = {
                    "prompt_tokens": usage.get("prompt_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0),
                    "total_tokens": usage.get("total_tokens", 0),
                }
                for key in self._total_usage:
                    self._total_usage[key] += self._last_usage.get(key, 0)
                logger.debug(
                    f"LLM tokens: {self._last_usage['total_tokens']} "
                    f"(in: {self._last_usage['prompt_tokens']}, "
                    f"out: {self._last_usage['completion_tokens']})"
                )
            return str(data["choices"][0]["message"]["content"])

    @property
    def model(self) -> str:
        return self._model

    @property
    def last_usage(self) -> dict[str, int] | None:
        """Token usage from the most recent chat completion call, or None."""
        return self._last_usage

    @property
    def total_usage(self) -> dict[str, int]:
        """Cumulative token usage across all calls on this client instance."""
        return dict(self._total_usage)

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> str:
        """Send a chat completion request with exponential backoff retry.

        Retries on: httpx.HTTPStatusError (rate limits, server errors),
        httpx.RequestError (network failures).
        Does NOT retry on: 401/403 (auth errors), LLMRequestError.
        """
        retry_decorator = retry(
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=30),
            retry=retry_if_exception_type(
                (httpx.HTTPStatusError, httpx.RequestError)
            ),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )
        return await retry_decorator(self._chat_impl)(
            messages, temperature, max_tokens
        )

    async def chat_json(
        self,
        messages: list[dict],
        schema_model: type[BaseModel],
        temperature: float = 0.1,
        max_tokens: int | None = None,
    ) -> BaseModel:
        """Send chat request and parse response into a Pydantic model.

        Three-layer strategy:
        1. Ask for JSON in the prompt
        2. Extract JSON from response, validate with Pydantic
        3. On failure, call a repair prompt once
        4. Still failing → LLMJsonParseError
        """
        response_text = await self.chat(messages, temperature=temperature, max_tokens=max_tokens)

        try:
            return _parse_json_response(response_text, schema_model)
        except (LLMJsonParseError, Exception):
            logger.info("First JSON parse attempt failed, trying repair...")
            repair_messages = messages + [
                {"role": "assistant", "content": response_text},
                {
                    "role": "user",
                    "content": (
                        "Your response was not valid JSON matching the required schema. "
                        "Please output ONLY valid JSON, without markdown code blocks or extra text. "
                        "The response must be a JSON object."
                    ),
                },
            ]
            repair_text = await self.chat(repair_messages, temperature=0.05, max_tokens=max_tokens)
            return _parse_json_response(repair_text, schema_model)


def _parse_json_response(text: str, schema_model: type[BaseModel]) -> BaseModel:
    """Extract JSON from LLM response and validate with Pydantic."""
    if not text or not text.strip():
        raise LLMJsonParseError("Empty response from LLM")

    # Try direct parse first
    try:
        data = json.loads(text.strip())
        return schema_model.model_validate(data)
    except (json.JSONDecodeError, ValueError):
        pass

    # Try extracting from markdown code block
    m = _JSON_BLOCK_PATTERN.search(text)
    if m:
        try:
            data = json.loads(m.group(1).strip())
            return schema_model.model_validate(data)
        except (json.JSONDecodeError, ValueError) as exc:
            raise LLMJsonParseError(f"JSON in code block failed validation: {exc}") from exc

    # Try finding JSON object with regex
    obj_match = re.search(r"\{[\s\S]*\}", text)
    if obj_match:
        try:
            data = json.loads(obj_match.group(0))
            return schema_model.model_validate(data)
        except (json.JSONDecodeError, ValueError) as exc:
            raise LLMJsonParseError(f"Extracted JSON object failed validation: {exc}") from exc

    raise LLMJsonParseError(f"Could not extract valid JSON from response: {text[:200]}...")
