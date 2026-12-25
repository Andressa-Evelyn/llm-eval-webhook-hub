from datetime import date, datetime, timezone

import httpx
import pytest

from app.schemas.evaluation import EvaluationRecord
from daily_summary_builder import DailySummary
from discord_sender import (
    DISCORD_WEBHOOK_URL_ENV,
    build_discord_payload,
    send_daily_summary,
)


def _make_record(id: str, status: str) -> EvaluationRecord:
    return EvaluationRecord(
        id=id,
        received_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        idempotency_key=f"key-{id}",
        prompt="Qual é a capital da França?",
        model_response="A capital da França é Paris.",
        model_name="gpt-4o-mini",
        latency_ms=420,
        status=status,
        quality_score=1.0 if status == "aprovado" else 0.4,
        objective_checks=[],
        classification_reason="motivo",
    )


def _summary(
    day: date = date(2026, 1, 1),
    counts_by_status: dict | None = None,
    pending: list[EvaluationRecord] | None = None,
) -> DailySummary:
    counts = counts_by_status or {"aprovado": 0, "revisar": 0, "reprovado": 0}
    return DailySummary(
        day=day,
        total=sum(counts.values()),
        counts_by_status=counts,
        pending=pending or [],
    )


def test_build_discord_payload_has_username_and_title_with_the_day():
    payload = build_discord_payload(_summary(day=date(2026, 3, 15)))

    assert payload["username"] == "LLM Eval Hub"
    assert payload["embeds"][0]["title"] == "Resumo diário — 2026-03-15"


def test_build_discord_payload_fields_reflect_counts_and_approval_rate():
    payload = build_discord_payload(
        _summary(counts_by_status={"aprovado": 3, "revisar": 1, "reprovado": 1})
    )

    fields = {field["name"]: field["value"] for field in payload["embeds"][0]["fields"]}
    assert fields["Total"] == "5"
    assert fields["Aprovado"] == "3"
    assert fields["Revisar"] == "1"
    assert fields["Reprovado"] == "1"
    assert fields["Taxa de aprovação"] == "60%"


def test_build_discord_payload_approval_rate_is_na_when_no_evaluations():
    payload = build_discord_payload(_summary())

    fields = {field["name"]: field["value"] for field in payload["embeds"][0]["fields"]}
    assert fields["Taxa de aprovação"] == "N/A"


def test_build_discord_payload_omits_pending_field_when_there_are_no_pendencies():
    payload = build_discord_payload(_summary(counts_by_status={"aprovado": 1}))

    names = [field["name"] for field in payload["embeds"][0]["fields"]]
    assert not any(name.startswith("Pendências") for name in names)


def test_build_discord_payload_lists_pending_records():
    pending = [_make_record("1", "reprovado"), _make_record("2", "revisar")]
    payload = build_discord_payload(
        _summary(counts_by_status={"aprovado": 1, "revisar": 1, "reprovado": 1}, pending=pending)
    )

    fields = {field["name"]: field["value"] for field in payload["embeds"][0]["fields"]}
    assert "Pendências (2)" in fields
    assert "`1` (reprovado)" in fields["Pendências (2)"]
    assert "`2` (revisar)" in fields["Pendências (2)"]


def test_build_discord_payload_truncates_long_pending_lists():
    pending = [_make_record(str(i), "reprovado") for i in range(15)]
    payload = build_discord_payload(
        _summary(counts_by_status={"reprovado": 15}, pending=pending)
    )

    fields = {field["name"]: field["value"] for field in payload["embeds"][0]["fields"]}
    value = fields["Pendências (15)"]
    assert value.count("`") == 20  # 10 ids mostrados, 2 crases cada
    assert "... e mais 5" in value


@pytest.mark.parametrize(
    "counts_by_status,expected_color",
    [
        ({}, 0x95A5A6),
        ({"aprovado": 9, "revisar": 1}, 0x2ECC71),
        ({"aprovado": 5, "revisar": 5}, 0xF1C40F),
        ({"aprovado": 1, "reprovado": 9}, 0xE74C3C),
    ],
)
def test_build_discord_payload_color_follows_approval_rate(counts_by_status, expected_color):
    payload = build_discord_payload(_summary(counts_by_status=counts_by_status))

    assert payload["embeds"][0]["color"] == expected_color


@pytest.fixture
def captured_requests(monkeypatch):
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr("discord_sender.httpx.post", fake_post)
    return calls


def test_send_daily_summary_posts_the_payload_to_the_given_url(captured_requests):
    send_daily_summary(_summary(), webhook_url="https://discord.example/webhook")

    assert len(captured_requests) == 1
    assert captured_requests[0]["url"] == "https://discord.example/webhook"
    assert captured_requests[0]["json"] == build_discord_payload(_summary())


def test_send_daily_summary_falls_back_to_env_var(monkeypatch, captured_requests):
    monkeypatch.setenv(DISCORD_WEBHOOK_URL_ENV, "https://discord.example/from-env")

    send_daily_summary(_summary())

    assert captured_requests[0]["url"] == "https://discord.example/from-env"


def test_send_daily_summary_raises_when_no_url_configured(monkeypatch):
    monkeypatch.delenv(DISCORD_WEBHOOK_URL_ENV, raising=False)

    with pytest.raises(RuntimeError):
        send_daily_summary(_summary())


def test_send_daily_summary_raises_on_http_error(monkeypatch):
    def failing_post(url, json=None, timeout=None):
        return httpx.Response(500, request=httpx.Request("POST", url))

    monkeypatch.setattr("discord_sender.httpx.post", failing_post)

    with pytest.raises(httpx.HTTPStatusError):
        send_daily_summary(_summary(), webhook_url="https://discord.example/webhook")
