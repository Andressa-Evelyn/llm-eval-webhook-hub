from datetime import date, datetime, timezone

from app.schemas.evaluation import EvaluationListResponse, EvaluationRecord
from daily_summary_builder import build_daily_summary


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


class _FakeApiClient:
    """Dublê de EvaluationApiClient que devolve páginas pré-definidas, pra
    testar a agregação sem depender de HTTP de verdade (isso já é coberto em
    test_api_client.py)."""

    def __init__(self, pages: list[EvaluationListResponse]) -> None:
        self._pages = pages
        self.calls: list[dict] = []

    def list_evaluations(
        self, status=None, received_from=None, received_to=None, limit=50, offset=0
    ) -> EvaluationListResponse:
        self.calls.append(
            {
                "status": status,
                "received_from": received_from,
                "received_to": received_to,
                "limit": limit,
                "offset": offset,
            }
        )
        return self._pages[len(self.calls) - 1]


def test_build_daily_summary_aggregates_counts_and_approval_rate():
    records = [
        _make_record("1", "aprovado"),
        _make_record("2", "aprovado"),
        _make_record("3", "reprovado"),
        _make_record("4", "revisar"),
    ]
    client = _FakeApiClient([EvaluationListResponse(items=records, total=4, limit=200, offset=0)])

    summary = build_daily_summary(client, day=date(2026, 1, 1))

    assert summary.total == 4
    assert summary.counts_by_status == {"aprovado": 2, "revisar": 1, "reprovado": 1}
    assert summary.approval_rate == 0.5


def test_build_daily_summary_collects_pending_reprovado_and_revisar_in_order():
    records = [
        _make_record("1", "aprovado"),
        _make_record("2", "reprovado"),
        _make_record("3", "revisar"),
    ]
    client = _FakeApiClient([EvaluationListResponse(items=records, total=3, limit=200, offset=0)])

    summary = build_daily_summary(client, day=date(2026, 1, 1))

    assert [record.id for record in summary.pending] == ["2", "3"]


def test_build_daily_summary_with_no_evaluations_has_none_approval_rate():
    client = _FakeApiClient([EvaluationListResponse(items=[], total=0, limit=200, offset=0)])

    summary = build_daily_summary(client, day=date(2026, 1, 1))

    assert summary.total == 0
    assert summary.approval_rate is None
    assert summary.pending == []


def test_build_daily_summary_paginates_through_multiple_pages():
    page1 = [_make_record(str(i), "aprovado") for i in range(200)]
    page2 = [_make_record(str(i), "aprovado") for i in range(200, 250)]
    client = _FakeApiClient(
        [
            EvaluationListResponse(items=page1, total=250, limit=200, offset=0),
            EvaluationListResponse(items=page2, total=250, limit=200, offset=200),
        ]
    )

    summary = build_daily_summary(client, day=date(2026, 1, 1))

    assert summary.total == 250
    assert len(client.calls) == 2
    assert client.calls[0]["offset"] == 0
    assert client.calls[1]["offset"] == 200


def test_build_daily_summary_filters_by_the_target_day():
    client = _FakeApiClient([EvaluationListResponse(items=[], total=0, limit=200, offset=0)])

    build_daily_summary(client, day=date(2026, 3, 15))

    assert client.calls[0]["received_from"] == date(2026, 3, 15)
    assert client.calls[0]["received_to"] == date(2026, 3, 15)
    assert client.calls[0]["status"] is None


def test_build_daily_summary_defaults_to_todays_date_in_utc(monkeypatch):
    import daily_summary_builder

    fixed_now = datetime(2026, 6, 1, 23, 30, tzinfo=timezone.utc)

    class _FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(daily_summary_builder, "datetime", _FixedDatetime)
    client = _FakeApiClient([EvaluationListResponse(items=[], total=0, limit=200, offset=0)])

    summary = build_daily_summary(client)

    assert summary.day == date(2026, 6, 1)
