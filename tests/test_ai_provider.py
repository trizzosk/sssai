import pytest

from modules.ai.provider import (
    AIProviderError,
    coerce_ai_client,
    get_ai_client,
    get_configured_provider,
)
from modules.ai.schema import AIResponse


class DummyClient:
    provider_name = "dummy"

    def create_message(self, **kwargs):
        return AIResponse(provider_name="dummy")

    def normalize_response(self, response):
        return response

    def raw_client(self):
        return self


def test_get_configured_provider_defaults_to_anthropic(monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    assert get_configured_provider() == "anthropic"


def test_get_ai_client_uses_provider_factory(monkeypatch):
    sentinel = DummyClient()
    monkeypatch.setattr("modules.ai.provider._build_anthropic_client", lambda: sentinel)
    assert get_ai_client("anthropic") is sentinel


def test_get_ai_client_uses_openai_provider_factory(monkeypatch):
    sentinel = DummyClient()
    monkeypatch.setattr("modules.ai.provider._build_openai_client", lambda: sentinel)
    assert get_ai_client("openai") is sentinel


def test_coerce_ai_client_returns_shared_client_instance():
    client = DummyClient()
    assert coerce_ai_client(client) is client


def test_coerce_ai_client_rejects_unknown_client_type():
    with pytest.raises(AIProviderError, match="Unsupported AI client type"):
        coerce_ai_client(object())


def test_anthropic_adapter_serializes_canonical_messages():
    from modules.ai.provider import AnthropicAIClient

    captured = {}

    class _Messages:
        def create(self, **kwargs):
            captured.update(kwargs)
            return type("Resp", (), {"content": [], "usage": None, "stop_reason": "end_turn"})()

    raw_client = type("RawClient", (), {"messages": _Messages()})()
    client = AnthropicAIClient(raw_client)

    client.create_message(
        messages=[
            {"role": "user", "content": "hello"},
            {
                "role": "assistant",
                "content": [
                    {"type": "text", "text": "thinking"},
                    {"type": "tool_call", "id": "tool-1", "name": "lookup", "input": {"q": "x"}},
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_call_id": "tool-1", "content": "done"},
                ],
            },
        ],
    )

    assert captured["messages"][1]["content"][1]["type"] == "tool_use"
    assert captured["messages"][2]["content"][0]["tool_use_id"] == "tool-1"


def test_anthropic_adapter_normalizes_tool_use_and_text_blocks():
    from modules.ai.provider import AnthropicAIClient

    text_block = type("Block", (), {"type": "text", "text": "hello"})()
    tool_block = type("Block", (), {"type": "tool_use", "id": "tool-1", "name": "lookup", "input": {"q": "x"}})()
    usage = type("Usage", (), {"input_tokens": 12, "output_tokens": 34})()
    response = type("Resp", (), {
        "content": [text_block, tool_block],
        "usage": usage,
        "stop_reason": "tool_use",
    })()
    raw_client = type("RawClient", (), {"messages": None})()
    client = AnthropicAIClient(raw_client)

    normalized = client.normalize_response(response)

    assert normalized.text == "hello"
    assert normalized.tool_calls[0].name == "lookup"
    assert normalized.usage.input_tokens == 12
    assert normalized.stop_reason == "tool_use"


def test_openai_adapter_serializes_messages_and_tools():
    from modules.ai.provider import OpenAIAIClient

    captured = {}

    class _Responses:
        def create(self, **kwargs):
            captured.update(kwargs)
            return type("Resp", (), {"output": [], "usage": None, "status": "completed", "output_text": ""})()

    raw_client = type("RawClient", (), {"responses": _Responses()})()
    client = OpenAIAIClient(raw_client)

    client.create_message(
        model="gpt-5.4-mini",
        max_tokens=123,
        system="system prompt",
        thinking={"type": "enabled", "budget_tokens": 4000},
        tools=[{
            "name": "lookup_weather",
            "description": "Look up weather",
            "input_schema": {"type": "object", "properties": {"city": {"type": "string"}}},
        }],
        messages=[
            {"role": "user", "content": "hello"},
            {
                "role": "assistant",
                "content": [
                    {"type": "text", "text": "thinking"},
                    {"type": "tool_call", "id": "call-1", "name": "lookup_weather", "input": {"city": "Paris"}},
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_call_id": "call-1", "content": {"temp_c": 20}},
                ],
            },
        ],
    )

    assert captured["model"] == "gpt-5.4-mini"
    assert captured["max_output_tokens"] == 123
    assert captured["instructions"] == "system prompt"
    assert captured["tools"][0]["type"] == "function"
    assert captured["input"][1]["role"] == "assistant"
    assert captured["input"][2]["type"] == "function_call"
    assert captured["input"][3]["type"] == "function_call_output"
    assert "thinking" not in captured


def test_openai_adapter_normalizes_message_and_function_call_output():
    from modules.ai.provider import OpenAIAIClient

    content_part = type("ContentPart", (), {"type": "output_text", "text": "hello"})()
    message_item = type("Item", (), {"type": "message", "content": [content_part]})()
    function_item = type("Item", (), {
        "type": "function_call",
        "call_id": "call-1",
        "name": "lookup_weather",
        "arguments": '{"city":"Paris"}',
    })()
    usage = type("Usage", (), {"input_tokens": 10, "output_tokens": 15})()
    response = type("Resp", (), {
        "output": [message_item, function_item],
        "usage": usage,
        "status": "completed",
        "output_text": "hello",
    })()
    raw_client = type("RawClient", (), {"responses": None})()
    client = OpenAIAIClient(raw_client)

    normalized = client.normalize_response(response)

    assert normalized.text == "hello"
    assert normalized.tool_calls[0].id == "call-1"
    assert normalized.tool_calls[0].input == {"city": "Paris"}
    assert normalized.usage.output_tokens == 15
    assert normalized.stop_reason == "tool_use"
