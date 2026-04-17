"""
Central configuration for provider-aware AI model selection and feature flags.

Tier system:
  AI_MODEL_DISCOVERY  — routine tool dispatch, discovery, HTTP parsing (fast/cheap)
  AI_MODEL_REASONING  — adapt_plan, exploitation decisions, attack-chain analysis
  AI_MODEL_CRITICAL   — opt-in high-stakes scans (most capable model)
  AI_MODEL_LIGHT      — heartbeat, monitors, summaries

Provider selection:
  AI_PROVIDER         — anthropic | openai

Back-compat:
  AI_MODEL            — alias for AI_MODEL_DISCOVERY (old single-model config)

Anthropic reasoning:
  EXTENDED_THINKING_BUDGET  — thinking token budget on supported Claude models

OpenAI reasoning:
  OPENAI_REASONING_EFFORT   — none | low | medium | high | xhigh

Feature flags:
  USE_AUTONOMOUS_AGENT — state-machine scan entry point in
                          modules/agent/autonomous_agent.py. Default false —
                          reserved for #173 migration (not currently wired).
"""

import os
from typing import Final


class AIConfigError(RuntimeError):
    """Raised when AI provider configuration is invalid."""


_SUPPORTED_PROVIDERS: Final[set[str]] = {"anthropic", "openai"}
_DEFAULT_PROVIDER: Final[str] = "anthropic"

_PROVIDER_DEFAULT_MODELS: Final[dict[str, dict[str, str]]] = {
    "anthropic": {
        "discovery": "claude-haiku-4-5-20251001",
        "reasoning": "claude-sonnet-4-6",
        "critical": "claude-opus-4-6",
        "light": "claude-haiku-4-5-20251001",
    },
    "openai": {
        "discovery": "gpt-5.4-mini",
        "reasoning": "gpt-5.4",
        "critical": "gpt-5.4",
        "light": "gpt-5.4-nano",
    },
}

_PROVIDER_API_KEY_ENVS: Final[dict[str, str]] = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
}

_PROVIDER_PRICING: Final[dict[str, dict[str, tuple[float, float]]]] = {
    "anthropic": {
        "claude-opus-4-6": (15.00, 75.00),
        "claude-opus-4-20250514": (15.00, 75.00),
        "claude-sonnet-4-6": (3.00, 15.00),
        "claude-sonnet-4-20250514": (3.00, 15.00),
        "claude-haiku-4-5-20251001": (0.80, 4.00),
    },
    "openai": {
        "gpt-5.4": (2.50, 15.00),
        "gpt-5.4-mini": (0.75, 4.50),
        "gpt-5.4-nano": (0.20, 1.25),
        "gpt-5.4-pro": (15.00, 120.00),
    },
}

_THINKING_CAPABLE_PREFIXES: Final[dict[str, tuple[str, ...]]] = {
    "anthropic": ("claude-opus-4", "claude-sonnet-4"),
    "openai": (),
}

_OPENAI_REASONING_CAPABLE_PREFIXES: Final[tuple[str, ...]] = (
    "gpt-5.4",
    "gpt-5.4-mini",
)

_OPENAI_REASONING_EFFORTS: Final[set[str]] = {"none", "low", "medium", "high", "xhigh"}

_MODEL_CAPABILITIES: Final[dict[str, dict[str, dict[str, bool]]]] = {
    "anthropic": {
        "claude-haiku-4": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": False,
            "reasoning_effort": False,
        },
        "claude-sonnet-4": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": True,
            "reasoning_effort": False,
        },
        "claude-opus-4": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": True,
            "reasoning_effort": False,
        },
    },
    "openai": {
        "gpt-5.4": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": False,
            "reasoning_effort": True,
        },
        "gpt-5.4-mini": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": False,
            "reasoning_effort": True,
        },
        "gpt-5.4-nano": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": False,
            "reasoning_effort": True,
        },
        "gpt-5.4-pro": {
            "tool_calling": True,
            "max_output_tokens": True,
            "thinking": False,
            "reasoning_effort": True,
        },
    },
}


def _normalize_provider(value: str | None) -> str:
    provider = (value or _DEFAULT_PROVIDER).strip().lower() or _DEFAULT_PROVIDER
    if provider not in _SUPPORTED_PROVIDERS:
        raise AIConfigError(
            f"Unsupported AI provider '{provider}'. "
            f"Expected one of: {', '.join(sorted(_SUPPORTED_PROVIDERS))}."
        )
    return provider


def _infer_provider_from_model(model: str | None) -> str:
    m = (model or "").strip().lower()
    if m.startswith("claude-"):
        return "anthropic"
    if m.startswith("gpt-"):
        return "openai"
    return AI_PROVIDER


def _provider_defaults(provider: str | None = None) -> dict[str, str]:
    return _PROVIDER_DEFAULT_MODELS[_normalize_provider(provider or AI_PROVIDER)]


def get_provider_default_models(provider: str | None = None) -> dict[str, str]:
    """Return the default model tiers for a provider."""
    return dict(_provider_defaults(provider))


def _env_model(name: str, fallback: str) -> str:
    return os.environ.get(name, fallback).strip() or fallback


AI_PROVIDER = _normalize_provider(os.environ.get("AI_PROVIDER", _DEFAULT_PROVIDER))
_DEFAULT_MODELS = _provider_defaults(AI_PROVIDER)

# Discovery tier — fast and cheap; used for routine tool dispatch
AI_MODEL_DISCOVERY = os.environ.get("AI_MODEL_DISCOVERY") or os.environ.get("AI_MODEL") or _DEFAULT_MODELS["discovery"]

# Reasoning tier — used for adapt_plan, exploitation decisions, critic, attack chains
AI_MODEL_REASONING = _env_model("AI_MODEL_REASONING", _DEFAULT_MODELS["reasoning"])

# Critical tier — opt-in for highest-stakes scans
AI_MODEL_CRITICAL = _env_model("AI_MODEL_CRITICAL", _DEFAULT_MODELS["critical"])

# Light tier — heartbeat, monitors, summaries
AI_MODEL_LIGHT = _env_model("AI_MODEL_LIGHT", _DEFAULT_MODELS["light"])

# Back-compat alias
AI_MODEL = AI_MODEL_DISCOVERY

# Anthropic extended thinking budget (tokens). Default 0 = disabled.
EXTENDED_THINKING_BUDGET = int(os.environ.get("EXTENDED_THINKING_BUDGET", "0"))

# OpenAI reasoning effort is expressed separately from Anthropic thinking blocks.
OPENAI_REASONING_EFFORT = os.environ.get("OPENAI_REASONING_EFFORT", "medium").strip().lower() or "medium"
if OPENAI_REASONING_EFFORT not in _OPENAI_REASONING_EFFORTS:
    raise AIConfigError(
        f"Unsupported OPENAI_REASONING_EFFORT '{OPENAI_REASONING_EFFORT}'. "
        "Expected one of: none, low, medium, high, xhigh."
    )

# Feature flag for the state-machine agent (Issue #173) — NOT yet wired into
# the worker. Reserved for the future migration from while-loop to state
# machine. Leave false unless you are actively working on that migration.
USE_AUTONOMOUS_AGENT = os.environ.get("USE_AUTONOMOUS_AGENT", "false").lower() in (
    "1", "true", "yes", "on",
)

def get_provider_api_key_env(provider: str | None = None) -> str:
    """Return the required API key environment variable for a provider."""
    return _PROVIDER_API_KEY_ENVS[_normalize_provider(provider or AI_PROVIDER)]


def get_provider_api_key(provider: str | None = None) -> str:
    """Return the configured API key for a provider, or an empty string."""
    return os.environ.get(get_provider_api_key_env(provider), "").strip()


def has_provider_credentials(provider: str | None = None) -> bool:
    """Return True when the selected provider has a non-empty API key."""
    return bool(get_provider_api_key(provider))


def validate_provider_credentials(provider: str | None = None) -> None:
    """Raise an explicit config error when the selected provider has no API key."""
    selected = _normalize_provider(provider or AI_PROVIDER)
    env_name = get_provider_api_key_env(selected)
    if not has_provider_credentials(selected):
        raise AIConfigError(
            f"{selected} provider requires {env_name} to be set."
        )


def get_model_capabilities(model: str | None = None, provider: str | None = None) -> dict[str, bool]:
    """Return capability flags for a model under the selected provider."""
    m = (model or AI_MODEL_DISCOVERY).strip()
    selected = _normalize_provider(provider or _infer_provider_from_model(m))
    capabilities = _MODEL_CAPABILITIES[selected]
    for prefix, capability_flags in capabilities.items():
        if m.startswith(prefix):
            return dict(capability_flags)
    return {
        "tool_calling": False,
        "max_output_tokens": False,
        "thinking": False,
        "reasoning_effort": False,
    }


def _validate_model_belongs_to_provider(model: str, provider: str, label: str) -> None:
    inferred_provider = _infer_provider_from_model(model)
    if inferred_provider != provider:
        raise AIConfigError(
            f"{label} '{model}' is not compatible with AI_PROVIDER={provider}."
        )


def validate_model_capabilities(
    model: str,
    *,
    provider: str | None = None,
    label: str = "model",
    require_tool_calling: bool = False,
    require_max_output_tokens: bool = False,
    require_thinking_support: bool = False,
    require_reasoning_effort: bool = False,
) -> None:
    """Raise a config error when a model lacks required provider capabilities."""
    selected = _normalize_provider(provider or AI_PROVIDER)
    _validate_model_belongs_to_provider(model, selected, label)
    capabilities = get_model_capabilities(model, provider=selected)

    if require_tool_calling and not capabilities["tool_calling"]:
        raise AIConfigError(f"{label} '{model}' does not support tool calling.")
    if require_max_output_tokens and not capabilities["max_output_tokens"]:
        raise AIConfigError(f"{label} '{model}' does not support max output token controls.")
    if require_thinking_support and not capabilities["thinking"]:
        raise AIConfigError(f"{label} '{model}' does not support Anthropic thinking controls.")
    if require_reasoning_effort and not capabilities["reasoning_effort"]:
        raise AIConfigError(f"{label} '{model}' does not support OpenAI reasoning.effort controls.")


def validate_ai_configuration(provider: str | None = None) -> None:
    """Validate the globally configured provider and model tier defaults."""
    selected = _normalize_provider(provider or AI_PROVIDER)
    validate_provider_credentials(selected)

    validate_model_capabilities(
        AI_MODEL_DISCOVERY,
        provider=selected,
        label="AI_MODEL_DISCOVERY",
        require_tool_calling=True,
        require_max_output_tokens=True,
    )
    validate_model_capabilities(
        AI_MODEL_REASONING,
        provider=selected,
        label="AI_MODEL_REASONING",
        require_tool_calling=True,
        require_max_output_tokens=True,
    )
    validate_model_capabilities(
        AI_MODEL_CRITICAL,
        provider=selected,
        label="AI_MODEL_CRITICAL",
        require_tool_calling=True,
        require_max_output_tokens=True,
    )
    validate_model_capabilities(
        AI_MODEL_LIGHT,
        provider=selected,
        label="AI_MODEL_LIGHT",
        require_max_output_tokens=True,
    )

    if EXTENDED_THINKING_BUDGET > 0 and selected != "anthropic":
        raise AIConfigError(
            "EXTENDED_THINKING_BUDGET is only supported with AI_PROVIDER=anthropic."
        )
    if selected == "anthropic" and EXTENDED_THINKING_BUDGET > 0:
        validate_model_capabilities(
            AI_MODEL_REASONING,
            provider=selected,
            label="AI_MODEL_REASONING",
            require_thinking_support=True,
        )

    if selected != "openai" and OPENAI_REASONING_EFFORT != "medium":
        raise AIConfigError(
            "OPENAI_REASONING_EFFORT is only supported with AI_PROVIDER=openai."
        )
    if selected == "openai" and OPENAI_REASONING_EFFORT != "none":
        validate_model_capabilities(
            AI_MODEL_REASONING,
            provider=selected,
            label="AI_MODEL_REASONING",
            require_reasoning_effort=True,
        )


def resolve_scan_ai_settings(
    provider: str | None = None,
    model: str | None = None,
    discovery_model: str | None = None,
    critical_model: str | None = None,
    light_model: str | None = None,
) -> dict[str, str]:
    """Resolve provider/model settings for a single scan."""
    inferred_model = model or discovery_model or critical_model or light_model
    selected_provider = _normalize_provider(provider or _infer_provider_from_model(inferred_model))
    defaults = _provider_defaults(selected_provider)
    reasoning_model = (model or defaults["reasoning"]).strip() or defaults["reasoning"]
    selected_discovery = (discovery_model or defaults["discovery"]).strip() or defaults["discovery"]
    selected_critical = (critical_model or defaults["critical"]).strip() or defaults["critical"]
    selected_light = (light_model or defaults["light"]).strip() or defaults["light"]
    return {
        "provider": selected_provider,
        "reasoning_model": reasoning_model,
        "discovery_model": selected_discovery,
        "critical_model": selected_critical,
        "light_model": selected_light,
    }


def validate_scan_ai_configuration(
    provider: str | None = None,
    model: str | None = None,
    discovery_model: str | None = None,
    critical_model: str | None = None,
    light_model: str | None = None,
) -> None:
    """Validate the provider/model configuration required by the scan agent."""
    settings = resolve_scan_ai_settings(
        provider=provider,
        model=model,
        discovery_model=discovery_model,
        critical_model=critical_model,
        light_model=light_model,
    )
    selected = settings["provider"]
    validate_provider_credentials(selected)
    validate_model_capabilities(
        settings["discovery_model"],
        provider=selected,
        label="scan discovery model",
        require_tool_calling=True,
        require_max_output_tokens=True,
    )
    validate_model_capabilities(
        settings["light_model"],
        provider=selected,
        label="scan light model",
        require_max_output_tokens=True,
    )
    validate_model_capabilities(
        settings["critical_model"],
        provider=selected,
        label="scan critical model",
        require_tool_calling=True,
        require_max_output_tokens=True,
    )
    validate_model_capabilities(
        settings["reasoning_model"],
        provider=selected,
        label="scan ai_model",
        require_tool_calling=True,
        require_max_output_tokens=True,
    )
    if EXTENDED_THINKING_BUDGET > 0 and selected == "anthropic":
        validate_model_capabilities(
            settings["reasoning_model"],
            provider=selected,
            label="scan ai_model",
            require_thinking_support=True,
        )
    if OPENAI_REASONING_EFFORT != "none" and selected == "openai":
        validate_model_capabilities(
            settings["reasoning_model"],
            provider=selected,
            label="scan ai_model",
            require_reasoning_effort=True,
        )


def get_cost_per_1m(model: str | None = None, provider: str | None = None) -> tuple[float, float]:
    """Return (input_cost, output_cost) per 1M tokens for the given model."""
    m = model or AI_MODEL_DISCOVERY
    selected = _normalize_provider(provider or _infer_provider_from_model(m))
    pricing = _PROVIDER_PRICING[selected]
    if m in pricing:
        return pricing[m]
    for key, costs in pricing.items():
        if m.startswith(key):
            return costs
    defaults = _provider_defaults(selected)
    fallback_model = defaults["discovery"]
    return pricing.get(fallback_model, (0.0, 0.0))


def supports_thinking(model: str | None = None, provider: str | None = None) -> bool:
    """Return True if the model supports the extended thinking block."""
    m = model or AI_MODEL_DISCOVERY
    selected = _normalize_provider(provider or _infer_provider_from_model(m))
    prefixes = _THINKING_CAPABLE_PREFIXES[selected]
    return any(m.startswith(p) for p in prefixes)


def supports_reasoning_effort(model: str | None = None, provider: str | None = None) -> bool:
    """Return True if the selected model supports OpenAI reasoning effort controls."""
    m = model or AI_MODEL_REASONING
    selected = _normalize_provider(provider or _infer_provider_from_model(m))
    if selected != "openai":
        return False
    return any(m.startswith(prefix) for prefix in _OPENAI_REASONING_CAPABLE_PREFIXES)


def thinking_param(model: str | None = None, budget: int | None = None, provider: str | None = None) -> dict | None:
    """Return a `thinking={...}` kwarg dict for client.messages.create, or None to omit.

    Use as: `**({"thinking": thinking_param(model)} if thinking_param(model) else {})`
    """
    m = model or AI_MODEL_DISCOVERY
    selected = _normalize_provider(provider or _infer_provider_from_model(m))
    if selected != "anthropic":
        return None
    b = budget if budget is not None else EXTENDED_THINKING_BUDGET
    if b <= 0 or not supports_thinking(m):
        return None
    return {"type": "enabled", "budget_tokens": b}


def reasoning_param(model: str | None = None, effort: str | None = None, provider: str | None = None) -> dict | None:
    """Return an OpenAI `reasoning={...}` payload when supported, else None."""
    m = model or AI_MODEL_REASONING
    selected = _normalize_provider(provider or _infer_provider_from_model(m))
    if selected != "openai" or not supports_reasoning_effort(m, provider=selected):
        return None
    selected_effort = (effort or OPENAI_REASONING_EFFORT).strip().lower()
    if selected_effort not in _OPENAI_REASONING_EFFORTS:
        raise AIConfigError(
            f"Unsupported reasoning effort '{selected_effort}'. "
            "Expected one of: none, low, medium, high, xhigh."
        )
    return {"effort": selected_effort}
