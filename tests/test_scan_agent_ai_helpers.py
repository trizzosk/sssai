import pytest

from modules.agent.scan_agent import TokenTracker, _is_retryable_ai_error
from modules.ai.schema import AIResponse, AIUsage


_OpenAIStyleConnectionError = type(
    "APIConnectionError",
    (Exception,),
    {"__module__": "openai._exceptions"},
)

_AnthropicRateLimitError = type(
    "RateLimitError",
    (Exception,),
    {"__module__": "anthropic._exceptions", "status_code": 429},
)


def test_token_tracker_uses_model_specific_costs():
    tracker = TokenTracker()
    response = AIResponse(
        provider_name="test",
        usage=AIUsage(input_tokens=1_000_000, output_tokens=0),
    )

    tracker.record(response, caller="main", model="gpt-5.4")
    tracker.record(response, caller="light", model="gpt-5.4-nano")

    assert tracker.calls == 2
    assert tracker.by_model["gpt-5.4"]["cost_usd"] == 2.5
    assert tracker.by_model["gpt-5.4-nano"]["cost_usd"] == 0.2
    assert round(tracker.estimated_cost, 2) == 2.7


def test_retryable_ai_error_detection_is_provider_neutral():
    assert _is_retryable_ai_error(_OpenAIStyleConnectionError())
    assert _is_retryable_ai_error(_AnthropicRateLimitError())
    assert _is_retryable_ai_error(Exception()) is False


def test_run_scan_validates_configuration_before_client_creation(monkeypatch):
    from modules.agent import scan_agent

    sentinel_error = RuntimeError("invalid ai config")

    monkeypatch.setattr(
        scan_agent,
        "validate_scan_ai_configuration",
        lambda **kwargs: (_ for _ in ()).throw(sentinel_error),
    )
    monkeypatch.setattr(scan_agent, "get_ai_client", lambda: (_ for _ in ()).throw(AssertionError("should not create client")))

    with pytest.raises(RuntimeError, match="invalid ai config"):
        scan_agent.run_scan("scan-1", "https://example.com", "security", {})


@pytest.mark.parametrize(
    ("provider", "model"),
    [("anthropic", "claude-sonnet-4-6"), ("openai", "gpt-5.4-mini")],
)
def test_run_scan_uses_provider_override_when_constructing_client(monkeypatch, provider, model):
    from modules.agent import scan_agent

    captured = {}

    def _validate(**kwargs):
        captured["validated"] = kwargs

    def _get_client(provider=None):
        captured["provider"] = provider
        raise RuntimeError("stop after client selection")

    monkeypatch.setattr(scan_agent, "validate_scan_ai_configuration", _validate)
    monkeypatch.setattr(scan_agent, "get_ai_client", _get_client)

    with pytest.raises(RuntimeError, match="stop after client selection"):
        scan_agent.run_scan(
            "scan-1",
            "https://example.com",
            "security",
            {"ai_provider": provider, "ai_model": model},
        )

    assert captured["provider"] == provider
    assert captured["validated"]["provider"] == provider
    assert captured["validated"]["model"] == model
