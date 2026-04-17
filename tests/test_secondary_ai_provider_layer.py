import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from modules.ai.schema import AIResponse, AIToolCallBlock, AITextBlock
from modules.agent.critic_agent import challenge_finding
from modules.heartbeat.service import HeartbeatService, _generate_ai_summary
from modules.reports.executive_brief import _generate_ai_content


@pytest.mark.parametrize("provider_name", ["anthropic", "openai"])
def test_heartbeat_summary_uses_shared_ai_client(provider_name):
    fake_client = MagicMock()
    fake_client.create_message.return_value = AIResponse(
        provider_name=provider_name,
        output=[AITextBlock(text="All platform modules are healthy.")],
    )

    with patch("modules.heartbeat.service.get_ai_client", return_value=fake_client):
        summary = _generate_ai_summary([{"name": "API", "status": "up"}])

    assert summary == "All platform modules are healthy."
    fake_client.create_message.assert_called_once()


def test_heartbeat_tool_loop_uses_canonical_tool_messages():
    fake_client = MagicMock()
    fake_client.create_message.side_effect = [
        AIResponse(
            provider_name="openai",
            stop_reason="tool_use",
            output=[
                AIToolCallBlock(
                    id="call-1",
                    name="retry_stuck_scan",
                    input={"scan_id": "scan-123"},
                )
            ],
        ),
        AIResponse(
            provider_name="openai",
            stop_reason="end_turn",
            output=[AITextBlock(text="Retried the stuck scan and the platform is stable.")],
        ),
    ]

    service = HeartbeatService.__new__(HeartbeatService)
    service._handle_heartbeat_tool = MagicMock(return_value="Scan scan-123 re-queued.")

    with patch("modules.heartbeat.service.get_ai_client", return_value=fake_client):
        summary = service._generate_ai_summary_with_tools(
            [{"name": "ScanHealth", "status": "warning", "stuck_scans": [{"scan_id": "scan-123"}]}]
        )

    assert summary == "Retried the stuck scan and the platform is stable."
    service._handle_heartbeat_tool.assert_called_once_with("retry_stuck_scan", {"scan_id": "scan-123"})

    second_call_messages = fake_client.create_message.call_args_list[1].kwargs["messages"]
    assert second_call_messages[-2]["role"] == "assistant"
    assert second_call_messages[-1]["content"][0]["type"] == "tool_result"
    assert second_call_messages[-1]["content"][0]["tool_call_id"] == "call-1"


@pytest.mark.parametrize(
    ("provider", "model"),
    [("anthropic", "claude-sonnet-4-6"), ("openai", "gpt-5.4-mini")],
)
def test_scan_loop_provider_selection_smoke(provider, model):
    from modules.agent import scan_agent

    captured = {}

    def _validate(**kwargs):
        captured["validated"] = kwargs

    def _get_client(provider=None):
        captured["provider"] = provider
        raise RuntimeError("stop after provider selection")

    with patch.object(scan_agent, "validate_scan_ai_configuration", _validate):
        with patch.object(scan_agent, "get_ai_client", _get_client):
            with pytest.raises(RuntimeError, match="stop after provider selection"):
                scan_agent.run_scan(
                    "scan-smoke",
                    "https://example.com",
                    "security",
                    {"ai_provider": provider, "ai_model": model},
                )

    assert captured["provider"] == provider
    assert captured["validated"]["provider"] == provider


def test_executive_brief_ai_content_uses_shared_ai_client():
    fake_client = MagicMock()
    fake_client.create_message.return_value = AIResponse(
        provider_name="openai",
        output=[
            AITextBlock(
                text=json.dumps(
                    {
                        "risk_summary": "Executive summary.",
                        "business_impact": "Business impact.",
                        "budget_recommendation": "Budget guidance.",
                        "benchmark_comparison": "Benchmark comparison.",
                    }
                )
            )
        ],
    )

    with patch("modules.reports.executive_brief.get_ai_client", return_value=fake_client):
        with patch("modules.config.AI_MODEL_LIGHT", "gpt-test-mini"):
            result = _generate_ai_content(
                report={"findings": []},
                scan_info={"target": "example.com"},
                top_risks=[],
                risk_score=42.0,
                severity_counts={"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0},
                financial_exposure={"low_estimate": 1000, "high_estimate": 5000},
            )

    assert result["risk_summary"] == "Executive summary."
    fake_client.create_message.assert_called_once()


def test_campaign_cross_target_analysis_uses_shared_ai_client():
    try:
        from modules.api.routes.campaigns import _run_ai_cross_target_analysis
    except ModuleNotFoundError as exc:
        if exc.name == "fastapi":
            return
        raise

    fake_client = MagicMock()
    fake_client.create_message.return_value = AIResponse(
        provider_name="openai",
        output=[
            AITextBlock(
                text=json.dumps(
                    {
                        "shared_vulnerabilities": [],
                        "inconsistencies": [],
                        "lateral_movement_paths": [],
                        "aggregate_risk_score": 4.2,
                        "summary": "Campaign summary.",
                    }
                )
            )
        ],
    )

    campaign = SimpleNamespace(
        name="Spring Campaign",
        scan_type="web",
        targets=["app.example.com", "api.example.com"],
    )
    scan_reports = {
        "scan-1": {
            "target": "app.example.com",
            "report": {"risk_score": 5, "summary": "Summary", "findings": []},
        }
    }

    with patch("modules.api.routes.campaigns.get_ai_client", return_value=fake_client):
        with patch("modules.api.routes.campaigns.AI_MODEL", "gpt-test"):
            result = _run_ai_cross_target_analysis(campaign, scan_reports)

    assert result["summary"] == "Campaign summary."
    fake_client.create_message.assert_called_once()


def test_critic_agent_uses_shared_ai_client():
    fake_client = MagicMock()
    fake_client.create_message.return_value = AIResponse(
        provider_name="openai",
        output=[
            AITextBlock(
                text=json.dumps(
                    {
                        "verdict": "accept",
                        "confidence": 0.92,
                        "counter_hypotheses": [],
                        "falsification_tests": [],
                        "missing_evidence": [],
                        "summary": "Evidence is sufficient.",
                    }
                )
            )
        ],
    )

    with patch("modules.agent.critic_agent.get_ai_client", return_value=fake_client):
        with patch("modules.agent.critic_agent._critic_model", return_value="gpt-test-mini"):
            result = challenge_finding({"title": "SQL Injection", "severity": "critical"})

    assert result["verdict"] == "accept"
    assert result["model"] == "gpt-test-mini"


def test_completed_scan_chat_reply_uses_shared_ai_client():
    try:
        from modules.api import main as api_main
    except ModuleNotFoundError as exc:
        if exc.name == "fastapi":
            return
        raise

    class ImmediateThread:
        def __init__(self, target=None, daemon=None, **kwargs):
            self._target = target

        def start(self):
            if self._target:
                self._target()

    class FakeRedis:
        def __init__(self):
            self.items = []

        def lrange(self, key, start, end):
            history = [
                {"role": "human", "message": "What did the scan find?"},
                {"role": "agent", "message": "It found a few issues."},
            ]
            return [json.dumps(item).encode() for item in history]

        def rpush(self, key, value):
            self.items.append((key, json.loads(value)))

        def expire(self, key, ttl):
            return None

    fake_client = MagicMock()
    fake_client.create_message.return_value = AIResponse(
        provider_name="openai",
        output=[AITextBlock(text="The report shows one high-risk issue.")],
    )
    fake_storage = MagicMock()
    fake_storage.get_json.return_value = {"findings": [{"severity": "high", "title": "SQLi"}]}
    fake_redis = FakeRedis()
    scan = SimpleNamespace(scan_type="web", target="example.com", status="completed")

    with patch("modules.api.main.get_ai_client", return_value=fake_client):
        with patch("threading.Thread", ImmediateThread):
            with patch("modules.infra.get_storage", return_value=fake_storage):
                api_main._answer_chat_with_ai("scan-1", scan, "What did the scan find?", fake_redis)

    assert fake_redis.items
    assert fake_redis.items[-1][0] == "scan:chat:history:scan-1"
    assert fake_redis.items[-1][1]["message"] == "The report shows one high-risk issue."
