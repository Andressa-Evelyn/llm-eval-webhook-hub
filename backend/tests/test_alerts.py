from datetime import datetime, timezone

import httpx
import pytest

from app.alerts import ALERT_WEBHOOK_URL_ENV, send_critical_alert
from app.schemas.evaluation import EvaluationCheckDetail, EvaluationRecord


def _record(status: str = "reprovado", **overrides) -> EvaluationRecord:
    base = dict(
        id="eval-1",
        received_at=datetime.now(timezone.utc),
        idempotency_key="key-1",
        prompt="Qual é a capital da França?",
        model_response="Error: something went wrong",
        model_name="gpt-4o-mini",
        latency_ms=420,
        status=status,
        quality_score=0.0,
        objective_checks=[
            EvaluationCheckDetail(name="forbidden_patterns", passed=False, reason="padrão proibido"),
            EvaluationCheckDetail(name="not_empty", passed=True, reason="ok"),
        ],
        classification_reason="checagem(ns) objetiva(s) falharam: forbidden_patterns",
    )
    base.update(overrides)
    return EvaluationRecord(**base)


@pytest.fixture
def captured_requests(monkeypatch):
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.alerts.httpx.post", fake_post)
    return calls


def test_sends_alert_when_reprovado_and_url_configured(monkeypatch, captured_requests):
    monkeypatch.setenv(ALERT_WEBHOOK_URL_ENV, "https://discord.example/webhook")

    send_critical_alert(_record())

    assert len(captured_requests) == 1
    call = captured_requests[0]
    assert call["url"] == "https://discord.example/webhook"
    assert call["json"]["evaluation_id"] == "eval-1"
    assert call["json"]["status"] == "reprovado"
    assert call["json"]["failed_checks"] == ["forbidden_patterns"]


@pytest.mark.parametrize("status", ["aprovado", "revisar"])
def test_does_not_send_alert_when_not_reprovado(monkeypatch, captured_requests, status):
    monkeypatch.setenv(ALERT_WEBHOOK_URL_ENV, "https://discord.example/webhook")

    send_critical_alert(_record(status=status))

    assert captured_requests == []


def test_does_not_send_alert_when_url_not_configured(monkeypatch, captured_requests):
    monkeypatch.delenv(ALERT_WEBHOOK_URL_ENV, raising=False)

    send_critical_alert(_record())

    assert captured_requests == []


def test_failed_alert_request_does_not_raise(monkeypatch):
    monkeypatch.setenv(ALERT_WEBHOOK_URL_ENV, "https://discord.example/webhook")

    def failing_post(url, json=None, timeout=None):
        raise httpx.ConnectError("boom", request=httpx.Request("POST", url))

    monkeypatch.setattr("app.alerts.httpx.post", failing_post)

    send_critical_alert(_record())  # não deve propagar a exceção
