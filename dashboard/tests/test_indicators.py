from datetime import date, datetime, timezone

from app.schemas.evaluation import EvaluationListResponse, EvaluationRecord
from indicators import build_indicators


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


def test_build_indicators_aggregates_counts_and_approval_rate():
    records = [
        _make_record("1", "aprovado"),
        _make_record("2", "aprovado"),
        _make_record("3", "reprovado"),
        _make_record("4", "revisar"),
    ]
    client = _FakeApiClient([EvaluationListResponse(items=records, total=4, limit=200, offset=0)])

    indicators = build_indicators(client, received_from=date(2026, 1, 1), received_to=date(2026, 1, 1))

    assert indicators.total == 4
    assert indicators.counts_by_status == {"aprovado": 2, "revisar": 1, "reprovado": 1}
    assert indicators.approval_rate == 0.5


def test_build_indicators_with_no_evaluations_has_none_approval_rate():
    client = _FakeApiClient([EvaluationListResponse(items=[], total=0, limit=200, offset=0)])

    indicators = build_indicators(client)

    assert indicators.total == 0
    assert indicators.approval_rate is None
    assert indicators.counts_by_status == {"aprovado": 0, "revisar": 0, "reprovado": 0}


def test_build_indicators_paginates_through_multiple_pages():
    page1 = [_make_record(str(i), "aprovado") for i in range(200)]
    page2 = [_make_record(str(i), "aprovado") for i in range(200, 250)]
    client = _FakeApiClient(
        [
            EvaluationListResponse(items=page1, total=250, limit=200, offset=0),
            EvaluationListResponse(items=page2, total=250, limit=200, offset=200),
        ]
    )

    indicators = build_indicators(client)

    assert indicators.total == 250
    assert len(client.calls) == 2
    assert client.calls[0]["offset"] == 0
    assert client.calls[1]["offset"] == 200


def test_build_indicators_without_period_sends_no_date_filters():
    client = _FakeApiClient([EvaluationListResponse(items=[], total=0, limit=200, offset=0)])

    build_indicators(client)

    assert client.calls[0]["received_from"] is None
    assert client.calls[0]["received_to"] is None
    assert client.calls[0]["status"] is None


def test_build_indicators_forwards_the_given_period():
    client = _FakeApiClient([EvaluationListResponse(items=[], total=0, limit=200, offset=0)])

    build_indicators(client, received_from=date(2026, 3, 1), received_to=date(2026, 3, 15))

    assert client.calls[0]["received_from"] == date(2026, 3, 1)
    assert client.calls[0]["received_to"] == date(2026, 3, 15)
