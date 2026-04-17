"""Provider-agnostic AI client helpers.

This package is the first step toward multi-provider AI support.
Business logic should construct clients through this module instead of
instantiating vendor SDKs directly.
"""

from .provider import (
    AIClientProtocol,
    AIProviderError,
    coerce_ai_client,
    get_ai_client,
    get_configured_provider,
)
from .schema import (
    AIResponse,
    AIToolCallBlock,
    AITextBlock,
    AIUsage,
    text_message,
    tool_result_block,
    tool_result_message,
)

__all__ = [
    "AIClientProtocol",
    "AIProviderError",
    "AIResponse",
    "AIToolCallBlock",
    "AITextBlock",
    "AIUsage",
    "coerce_ai_client",
    "get_ai_client",
    "get_configured_provider",
    "text_message",
    "tool_result_block",
    "tool_result_message",
]
