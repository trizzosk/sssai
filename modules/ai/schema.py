"""Canonical AI message and response schema.

This module defines the provider-neutral structures used by application code.
Provider adapters are responsible for translating between these structures and
vendor-specific request/response payloads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


CanonicalRole = Literal["user", "assistant"]
CanonicalStopReason = Literal["end_turn", "tool_use", "max_tokens", "error", "unknown"]


@dataclass(frozen=True)
class AIUsage:
    """Normalized token usage across providers."""

    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class AITextBlock:
    """Provider-neutral assistant text output."""

    text: str
    type: str = "text"

    def to_message_block(self) -> dict[str, Any]:
        return {"type": "text", "text": self.text}


@dataclass(frozen=True)
class AIToolCallBlock:
    """Provider-neutral tool call request."""

    id: str
    name: str
    input: dict[str, Any]
    type: str = "tool_call"

    def to_message_block(self) -> dict[str, Any]:
        return {
            "type": "tool_call",
            "id": self.id,
            "name": self.name,
            "input": self.input,
        }


CanonicalContentBlock = AITextBlock | AIToolCallBlock
CanonicalMessage = dict[str, Any]


@dataclass
class AIResponse:
    """Normalized response returned by a provider adapter."""

    provider_name: str
    stop_reason: str = "unknown"
    output: list[CanonicalContentBlock] = field(default_factory=list)
    usage: AIUsage = field(default_factory=AIUsage)
    raw_response: Any | None = None

    @property
    def text(self) -> str:
        return "".join(block.text for block in self.output if isinstance(block, AITextBlock))

    @property
    def tool_calls(self) -> list[AIToolCallBlock]:
        return [block for block in self.output if isinstance(block, AIToolCallBlock)]

    def assistant_message(self) -> CanonicalMessage:
        return {
            "role": "assistant",
            "content": [block.to_message_block() for block in self.output],
        }


def text_message(role: CanonicalRole, text: str) -> CanonicalMessage:
    return {"role": role, "content": text}


def tool_result_block(
    tool_call_id: str,
    content: Any,
    *,
    is_error: bool = False,
) -> dict[str, Any]:
    block = {
        "type": "tool_result",
        "tool_call_id": tool_call_id,
        "content": content,
    }
    if is_error:
        block["is_error"] = True
    return block


def tool_result_message(results: list[dict[str, Any]]) -> CanonicalMessage:
    return {"role": "user", "content": results}

