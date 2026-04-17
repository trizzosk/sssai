import importlib

import pytest

import modules.config as config_module


def _reload_config(monkeypatch, **env):
    relevant = [
        "AI_PROVIDER",
        "AI_MODEL",
        "AI_MODEL_DISCOVERY",
        "AI_MODEL_REASONING",
        "AI_MODEL_CRITICAL",
        "AI_MODEL_LIGHT",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "EXTENDED_THINKING_BUDGET",
        "OPENAI_REASONING_EFFORT",
    ]
    for key in relevant:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, str(value))
    return importlib.reload(config_module)


def test_config_defaults_to_anthropic_provider(monkeypatch):
    config = _reload_config(monkeypatch)

    assert config.AI_PROVIDER == "anthropic"
    assert config.AI_MODEL_DISCOVERY == "claude-haiku-4-5-20251001"
    assert config.AI_MODEL_REASONING == "claude-sonnet-4-6"
    assert config.AI_MODEL_CRITICAL == "claude-opus-4-6"
    assert config.AI_MODEL_LIGHT == "claude-haiku-4-5-20251001"


def test_config_uses_openai_default_tiers(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="openai")

    assert config.AI_PROVIDER == "openai"
    assert config.AI_MODEL_DISCOVERY == "gpt-5.4-mini"
    assert config.AI_MODEL_REASONING == "gpt-5.4"
    assert config.AI_MODEL_CRITICAL == "gpt-5.4"
    assert config.AI_MODEL_LIGHT == "gpt-5.4-nano"


def test_validate_provider_credentials_uses_selected_provider_env(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="openai")

    with pytest.raises(config.AIConfigError, match="OPENAI_API_KEY"):
        config.validate_provider_credentials()


def test_get_cost_per_1m_uses_openai_pricing(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="openai")

    assert config.get_cost_per_1m("gpt-5.4") == (2.50, 15.00)
    assert config.get_cost_per_1m("gpt-5.4-mini") == (0.75, 4.50)
    assert config.get_cost_per_1m("gpt-5.4-nano") == (0.20, 1.25)


def test_reasoning_and_thinking_helpers_are_provider_aware(monkeypatch):
    config = _reload_config(
        monkeypatch,
        AI_PROVIDER="openai",
        OPENAI_REASONING_EFFORT="high",
        EXTENDED_THINKING_BUDGET="4000",
    )

    assert config.thinking_param("gpt-5.4") is None
    assert config.reasoning_param("gpt-5.4") == {"effort": "high"}
    assert config.supports_reasoning_effort("gpt-5.4-mini") is True
    assert config.supports_thinking("gpt-5.4") is False


def test_validate_model_capabilities_rejects_provider_mismatch(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="openai", OPENAI_API_KEY="test-key")

    with pytest.raises(config.AIConfigError, match="AI_MODEL_REASONING"):
        config.validate_model_capabilities(
            "claude-sonnet-4-6",
            provider="openai",
            label="AI_MODEL_REASONING",
            require_tool_calling=True,
        )


def test_validate_ai_configuration_rejects_unsupported_thinking_combo(monkeypatch):
    config = _reload_config(
        monkeypatch,
        AI_PROVIDER="openai",
        OPENAI_API_KEY="test-key",
        EXTENDED_THINKING_BUDGET="2000",
    )

    with pytest.raises(config.AIConfigError, match="EXTENDED_THINKING_BUDGET"):
        config.validate_ai_configuration()


def test_validate_scan_ai_configuration_accepts_openai_defaults(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="openai", OPENAI_API_KEY="test-key")

    config.validate_scan_ai_configuration()
    assert config.get_model_capabilities(config.AI_MODEL_REASONING)["tool_calling"] is True


def test_resolve_scan_ai_settings_uses_provider_defaults(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="anthropic")

    resolved = config.resolve_scan_ai_settings(provider="openai")

    assert resolved["provider"] == "openai"
    assert resolved["reasoning_model"] == "gpt-5.4"
    assert resolved["light_model"] == "gpt-5.4-nano"


def test_validate_scan_ai_configuration_accepts_explicit_openai_override(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="anthropic", OPENAI_API_KEY="test-key")

    config.validate_scan_ai_configuration(provider="openai", model="gpt-5.4-mini")


def test_validate_scan_ai_configuration_rejects_override_provider_mismatch(monkeypatch):
    config = _reload_config(monkeypatch, AI_PROVIDER="openai", OPENAI_API_KEY="test-key")

    with pytest.raises(config.AIConfigError, match="scan ai_model"):
        config.validate_scan_ai_configuration(provider="openai", model="claude-sonnet-4-6")
