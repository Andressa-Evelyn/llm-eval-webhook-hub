from datetime import date

import pytest

import daily_summary
from daily_summary_builder import DailySummary

_SUMMARY = DailySummary(
    day=date(2026, 1, 1),
    total=2,
    counts_by_status={"aprovado": 1, "reprovado": 1},
    pending=[],
)


class _FakeApiClient:
    instances: list["_FakeApiClient"] = []

    def __init__(self) -> None:
        self.closed = False
        _FakeApiClient.instances.append(self)

    def __enter__(self) -> "_FakeApiClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def _reset_fake_client():
    _FakeApiClient.instances.clear()
    yield


def test_main_returns_zero_and_sends_the_built_summary(monkeypatch):
    sent = []

    monkeypatch.setattr(daily_summary, "EvaluationApiClient", _FakeApiClient)
    monkeypatch.setattr(daily_summary, "build_daily_summary", lambda client: _SUMMARY)
    monkeypatch.setattr(daily_summary, "send_daily_summary", lambda summary: sent.append(summary))

    exit_code = daily_summary.main()

    assert exit_code == 0
    assert sent == [_SUMMARY]
    assert _FakeApiClient.instances[0].closed is True


def test_main_returns_one_when_building_the_summary_fails(monkeypatch):
    def failing_build(client):
        raise RuntimeError("API fora do ar")

    monkeypatch.setattr(daily_summary, "EvaluationApiClient", _FakeApiClient)
    monkeypatch.setattr(daily_summary, "build_daily_summary", failing_build)
    monkeypatch.setattr(
        daily_summary,
        "send_daily_summary",
        lambda summary: pytest.fail("não deveria tentar enviar se o resumo falhou"),
    )

    exit_code = daily_summary.main()

    assert exit_code == 1
    assert _FakeApiClient.instances[0].closed is True


def test_main_returns_one_when_sending_to_discord_fails(monkeypatch):
    monkeypatch.setattr(daily_summary, "EvaluationApiClient", _FakeApiClient)
    monkeypatch.setattr(daily_summary, "build_daily_summary", lambda client: _SUMMARY)

    def failing_send(summary):
        raise RuntimeError("DISCORD_WEBHOOK_URL não configurada")

    monkeypatch.setattr(daily_summary, "send_daily_summary", failing_send)

    exit_code = daily_summary.main()

    assert exit_code == 1
