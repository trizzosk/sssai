"""Provider-agnostic AI client interface.

Phase 1 scope:
- define a shared client protocol for business logic
- route Anthropic construction through a common factory
- normalize response and message shapes for orchestration code

Future phases will add OpenAI and normalize response/message shapes.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from .schema import AIResponse, AIToolCallBlock, AITextBlock, AIUsage


class AIProviderError(RuntimeError):
    """Raised when an AI provider is unavailable or unsupported."""


@runtime_checkable
class AIClientProtocol(Protocol):
    """Minimal provider-agnostic client contract for application code."""

    provider_name: str

    def create_message(self, **kwargs: Any) -> AIResponse:
        """Create a normalized message response."""

    def normalize_response(self, response: Any) -> AIResponse:
        """Normalize a provider-native response."""

    def raw_client(self) -> Any:
        """Return the underlying provider SDK client."""


@dataclass
class AnthropicAIClient:
    """Thin Anthropic adapter that satisfies the shared AI client protocol."""

    _client: Any
    provider_name: str = "anthropic"

    def create_message(self, **kwargs: Any) -> AIResponse:
        payload = dict(kwargs)
        payload["messages"] = _serialize_messages_for_anthropic(payload.get("messages", []))
        response = self._client.messages.create(**payload)
        return self.normalize_response(response)

    def normalize_response(self, response: Any) -> AIResponse:
        return _normalize_anthropic_response(response)

    def raw_client(self) -> Any:
        return self._client


@dataclass
class OpenAIAIClient:
    """Thin OpenAI adapter backed by the Responses API."""

    _client: Any
    provider_name: str = "openai"

    def create_message(self, **kwargs: Any) -> AIResponse:
        payload = _build_openai_responses_payload(kwargs)
        response = self._client.responses.create(**payload)
        return self.normalize_response(response)

    def normalize_response(self, response: Any) -> AIResponse:
        return _normalize_openai_response(response)

    def raw_client(self) -> Any:
        return self._client


def get_configured_provider() -> str:
    """Return the configured AI provider.

    Defaults to Anthropic for backward compatibility while OpenAI support
    is still being introduced behind the abstraction.
    """
    try:
        from modules.config import AI_PROVIDER
    except Exception:
        return os.environ.get("AI_PROVIDER", "anthropic").strip().lower() or "anthropic"
    return AI_PROVIDER


def _build_anthropic_client() -> AnthropicAIClient:
    try:
        import anthropic
    except ImportError as exc:
        raise AIProviderError("Anthropic SDK is not installed") from exc
    return AnthropicAIClient(anthropic.Anthropic())


def _build_openai_client() -> OpenAIAIClient:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise AIProviderError("OpenAI SDK is not installed") from exc
    return OpenAIAIClient(OpenAI())


def _serialize_messages_for_anthropic(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    serialized = []
    for message in messages:
        serialized.append({
            "role": message["role"],
            "content": _serialize_content_for_anthropic(message.get("content", "")),
        })
    return serialized


def _serialize_content_for_anthropic(content: Any) -> Any:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return content

    blocks: list[Any] = []
    for block in content:
        if not isinstance(block, dict):
            blocks.append(block)
            continue

        block_type = block.get("type")
        if block_type == "text":
            blocks.append({
                "type": "text",
                "text": block.get("text", ""),
            })
        elif block_type == "tool_call":
            blocks.append({
                "type": "tool_use",
                "id": block.get("id", ""),
                "name": block.get("name", ""),
                "input": block.get("input", {}) or {},
            })
        elif block_type == "tool_result":
            blocks.append({
                "type": "tool_result",
                "tool_use_id": block.get("tool_call_id") or block.get("tool_use_id", ""),
                "content": block.get("content", ""),
                "is_error": bool(block.get("is_error", False)),
            })
        else:
            blocks.append(block)
    return blocks


def _normalize_anthropic_response(response: Any) -> AIResponse:
    output: list[AITextBlock | AIToolCallBlock] = []
    for block in getattr(response, "content", []) or []:
        block_type = getattr(block, "type", "")
        if block_type == "tool_use":
            output.append(
                AIToolCallBlock(
                    id=getattr(block, "id", ""),
                    name=getattr(block, "name", ""),
                    input=getattr(block, "input", {}) or {},
                )
            )
            continue

        text = getattr(block, "text", None)
        if text:
            output.append(AITextBlock(text=text))

    usage = getattr(response, "usage", None)
    normalized_usage = AIUsage(
        input_tokens=getattr(usage, "input_tokens", 0) or 0,
        output_tokens=getattr(usage, "output_tokens", 0) or 0,
    )
    stop_reason = getattr(response, "stop_reason", None) or "unknown"
    return AIResponse(
        provider_name="anthropic",
        stop_reason=stop_reason,
        output=output,
        usage=normalized_usage,
        raw_response=response,
    )


def _build_openai_responses_payload(kwargs: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": kwargs["model"],
        "input": _serialize_messages_for_openai(kwargs.get("messages", [])),
    }

    instructions = kwargs.get("system")
    if instructions:
        payload["instructions"] = instructions

    max_tokens = kwargs.get("max_tokens")
    if max_tokens is not None:
        payload["max_output_tokens"] = max_tokens

    tools = kwargs.get("tools")
    if tools:
        payload["tools"] = _serialize_tools_for_openai(tools)

    reasoning = kwargs.get("reasoning")
    if reasoning:
        payload["reasoning"] = reasoning

    text = kwargs.get("text")
    if text:
        payload["text"] = text

    store = kwargs.get("store")
    if store is not None:
        payload["store"] = store

    previous_response_id = kwargs.get("previous_response_id")
    if previous_response_id:
        payload["previous_response_id"] = previous_response_id

    return payload


def _serialize_messages_for_openai(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    serialized: list[dict[str, Any]] = []
    for message in messages:
        serialized.extend(_serialize_message_for_openai(message))
    return serialized


def _serialize_message_for_openai(message: dict[str, Any]) -> list[dict[str, Any]]:
    role = message["role"]
    content = message.get("content", "")

    if isinstance(content, str):
        return [{"role": role, "content": content}]

    if not isinstance(content, list):
        return [{"role": role, "content": str(content)}]

    items: list[dict[str, Any]] = []
    text_parts: list[str] = []

    def flush_text() -> None:
        if text_parts:
            items.append({"role": role, "content": "\n".join(part for part in text_parts if part)})
            text_parts.clear()

    for block in content:
        if not isinstance(block, dict):
            text_parts.append(str(block))
            continue

        block_type = block.get("type")
        if block_type == "text":
            text_parts.append(block.get("text", ""))
            continue

        if block_type == "tool_call":
            flush_text()
            items.append({
                "type": "function_call",
                "call_id": block.get("id", ""),
                "name": block.get("name", ""),
                "arguments": json.dumps(block.get("input", {}) or {}),
            })
            continue

        if block_type == "tool_result":
            flush_text()
            items.append({
                "type": "function_call_output",
                "call_id": block.get("tool_call_id") or block.get("tool_use_id", ""),
                "output": _stringify_tool_output(block.get("content", "")),
            })
            continue

        text_parts.append(str(block))

    flush_text()
    return items


def _serialize_tools_for_openai(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    serialized = []
    for tool in tools:
        serialized.append({
            "type": "function",
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
        })
    return serialized


def _stringify_tool_output(output: Any) -> str:
    if isinstance(output, str):
        return output
    try:
        return json.dumps(output)
    except Exception:
        return str(output)


def _normalize_openai_response(response: Any) -> AIResponse:
    output: list[AITextBlock | AIToolCallBlock] = []
    for item in getattr(response, "output", []) or []:
        item_type = _value(item, "type")

        if item_type == "function_call":
            raw_arguments = _value(item, "arguments", "{}")
            parsed_arguments: dict[str, Any]
            if isinstance(raw_arguments, str):
                try:
                    parsed_arguments = json.loads(raw_arguments) if raw_arguments else {}
                except json.JSONDecodeError:
                    parsed_arguments = {"raw_arguments": raw_arguments}
            elif isinstance(raw_arguments, dict):
                parsed_arguments = raw_arguments
            else:
                parsed_arguments = {}

            output.append(
                AIToolCallBlock(
                    id=_value(item, "call_id") or _value(item, "id", ""),
                    name=_value(item, "name", ""),
                    input=parsed_arguments,
                )
            )
            continue

        if item_type == "message":
            for part in _value(item, "content", []) or []:
                part_type = _value(part, "type")
                if part_type in ("output_text", "text"):
                    text = _value(part, "text", "")
                    if text:
                        output.append(AITextBlock(text=text))
            continue

        if item_type in ("output_text", "text"):
            text = _value(item, "text", "")
            if text:
                output.append(AITextBlock(text=text))

    if not any(isinstance(block, AITextBlock) for block in output):
        output_text = getattr(response, "output_text", "") or ""
        if output_text:
            output.append(AITextBlock(text=output_text))

    usage = getattr(response, "usage", None)
    normalized_usage = AIUsage(
        input_tokens=_value(usage, "input_tokens", 0) or 0,
        output_tokens=_value(usage, "output_tokens", 0) or 0,
    )

    stop_reason = _infer_openai_stop_reason(response, output)
    return AIResponse(
        provider_name="openai",
        stop_reason=stop_reason,
        output=output,
        usage=normalized_usage,
        raw_response=response,
    )


def _infer_openai_stop_reason(response: Any, output: list[AITextBlock | AIToolCallBlock]) -> str:
    if any(isinstance(block, AIToolCallBlock) for block in output):
        return "tool_use"

    status = getattr(response, "status", None)
    if status == "completed":
        return "end_turn"
    if status == "incomplete":
        incomplete_details = getattr(response, "incomplete_details", None)
        reason = _value(incomplete_details, "reason", "")
        if reason in {"max_output_tokens", "max_tokens"}:
            return "max_tokens"
    if any(isinstance(block, AITextBlock) for block in output):
        return "end_turn"
    return "unknown"


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def get_ai_client(provider: str | None = None) -> AIClientProtocol:
    """Construct an AI client for the selected provider."""
    selected = (provider or get_configured_provider()).strip().lower()
    if selected == "anthropic":
        return _build_anthropic_client()
    if selected == "openai":
        return _build_openai_client()
    raise AIProviderError(f"Unsupported AI provider: {selected}")


def coerce_ai_client(client: Any | None = None, provider: str | None = None) -> AIClientProtocol:
    """Return a shared AI client wrapper for an existing client or provider."""
    if client is None:
        return get_ai_client(provider=provider)
    if isinstance(client, AIClientProtocol):
        return client

    try:
        import anthropic
    except ImportError:
        anthropic = None

    if anthropic is not None and isinstance(client, anthropic.Anthropic):
        return AnthropicAIClient(client)

    try:
        from openai import OpenAI
    except ImportError:
        OpenAI = None

    if OpenAI is not None and isinstance(client, OpenAI):
        return OpenAIAIClient(client)

    raise AIProviderError(
        f"Unsupported AI client type: {type(client).__name__}. "
        "Pass a shared AI client from modules.ai or a compatible Anthropic/OpenAI client."
    )
