import json

import pytest
from pydantic import BaseModel
from pytest_httpx import HTTPXMock

from app.llm.client import OpenAICompatibleClient, _parse_json_response
from app.errors import LLMJsonParseError


class SampleModel(BaseModel):
    name: str
    value: int


class TestParseJsonResponse:
    def test_parses_direct_json(self):
        result = _parse_json_response('{"name": "test", "value": 42}', SampleModel)
        assert isinstance(result, SampleModel)
        assert result.name == "test"
        assert result.value == 42

    def test_parses_json_in_code_block(self):
        text = '```json\n{"name": "test", "value": 42}\n```'
        result = _parse_json_response(text, SampleModel)
        assert result.name == "test"
        assert result.value == 42

    def test_parses_json_without_lang_specifier(self):
        text = '```\n{"name": "test", "value": 42}\n```'
        result = _parse_json_response(text, SampleModel)
        assert result.name == "test"

    def test_extracts_json_object_from_text(self):
        text = 'Here is the result: {"name": "test", "value": 42}. Done.'
        result = _parse_json_response(text, SampleModel)
        assert result.name == "test"

    def test_empty_response_raises(self):
        with pytest.raises(LLMJsonParseError):
            _parse_json_response("", SampleModel)

    def test_invalid_json_raises(self):
        with pytest.raises(LLMJsonParseError):
            _parse_json_response("not json at all", SampleModel)


class TestOpenAICompatibleClient:
    def test_chat_success(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="https://api.example.com/v1/chat/completions",
            method="POST",
            json={
                "choices": [{"message": {"content": "Hello, world!"}}]
            },
        )

        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="test-key",
            model="test-model",
        )

        import asyncio
        result = asyncio.run(client.chat([
            {"role": "user", "content": "Hi"}
        ]))
        assert result == "Hello, world!"

    def test_chat_sends_correct_headers(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="https://api.example.com/v1/chat/completions",
            method="POST",
            json={"choices": [{"message": {"content": "OK"}}]},
        )

        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="my-api-key",
            model="gpt-4",
        )

        import asyncio
        asyncio.run(client.chat([{"role": "user", "content": "Hi"}]))

        request = httpx_mock.get_request()
        assert request is not None
        headers = dict(request.headers)
        assert headers["authorization"] == "Bearer my-api-key"
        body = json.loads(request.content)
        assert body["model"] == "gpt-4"
        assert body["messages"] == [{"role": "user", "content": "Hi"}]

    def test_chat_json_success(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="https://api.example.com/v1/chat/completions",
            method="POST",
            json={"choices": [{"message": {"content": '{"name": "result", "value": 99}'}}]},
        )

        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="test-key",
            model="test-model",
        )

        import asyncio
        result = asyncio.run(client.chat_json(
            [{"role": "user", "content": "Give me JSON"}],
            SampleModel,
        ))
        assert isinstance(result, SampleModel)
        assert result.name == "result"
        assert result.value == 99

    def test_chat_json_repair_on_first_failure(self, httpx_mock: HTTPXMock):
        # First response: invalid JSON
        # Second response (repair): valid JSON
        httpx_mock.add_response(
            url="https://api.example.com/v1/chat/completions",
            method="POST",
            json={"choices": [{"message": {"content": "not valid json!!!"}}]},
        )
        httpx_mock.add_response(
            url="https://api.example.com/v1/chat/completions",
            method="POST",
            json={"choices": [{"message": {"content": '{"name": "fixed", "value": 1}'}}]},
        )

        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="test-key",
            model="test-model",
        )

        import asyncio
        result = asyncio.run(client.chat_json(
            [{"role": "user", "content": "JSON please"}],
            SampleModel,
        ))
        assert result.name == "fixed"
        assert len(httpx_mock.get_requests()) == 2

    def test_uses_settings_defaults(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            url="https://api.example.com/v1/chat/completions",
            json={"choices": [{"message": {"content": "OK"}}]},
        )

        client = OpenAICompatibleClient()
        assert client.model == "replace_me"

        import asyncio
        result = asyncio.run(client.chat([{"role": "user", "content": "Hi"}]))
        assert result == "OK"
