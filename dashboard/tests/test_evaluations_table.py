from datetime import date, datetime, timezone

from app.schemas.evaluation import EvaluationListResponse, EvaluationRecord
from evaluations_table import build_rows, fetch_page


def _make_record(id: str, status: str = "aprovado", prompt: str = "prompt curto") -> EvaluationRecord:
    return EvaluationRecord(
        id=id,
        received_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        idempotency_key=f"key-{id}",
        prompt=prompt,
        model_response="resposta",
        model_name="gpt-4o-mini",
        latency_ms=420,
        status=status,
        quality_score=1.0 if status == "aprovado" else 0.4,
        objective_checks=[],
        classification_reason="motivo",
    )


class _FakeApiClient:
    """Dublê de EvaluationApiClient que devolve uma página fixa, pra testar a
    tradução de número de página -> limit/offset sem depender de HTTP de
    verdade (isso já é coberto em test_api_client.py)."""

    def __init__(self, response: EvaluationListResponse) -> None:
        self._response = response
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
        return self._response


def test_fetch_page_converts_page_number_to_offset():
    client = _FakeApiClient(EvaluationListResponse(items=[], total=0, limit=20, offset=40))

    fetch_page(client, page=3, page_size=20)

    assert client.calls[0]["limit"] == 20
    assert client.calls[0]["offset"] == 40


def test_fetch_page_first_page_has_zero_offset():
    client = _FakeApiClient(EvaluationListResponse(items=[], total=0, limit=20, offset=0))

    fetch_page(client, page=1, page_size=20)

    assert client.calls[0]["offset"] == 0


def test_fetch_page_forwards_filters():
    client = _FakeApiClient(EvaluationListResponse(items=[], total=0, limit=20, offset=0))

    fetch_page(
        client,
        status="reprovado",
        received_from=date(2026, 1, 1),
        received_to=date(2026, 1, 31),
    )

    assert client.calls[0]["status"] == "reprovado"
    assert client.calls[0]["received_from"] == date(2026, 1, 1)
    assert client.calls[0]["received_to"] == date(2026, 1, 31)


def test_total_pages_rounds_up():
    client = _FakeApiClient(EvaluationListResponse(items=[], total=41, limit=20, offset=0))

    page = fetch_page(client, page_size=20)

    assert page.total_pages == 3


def test_total_pages_exact_division():
    client = _FakeApiClient(EvaluationListResponse(items=[], total=40, limit=20, offset=0))

    page = fetch_page(client, page_size=20)

    assert page.total_pages == 2


def test_total_pages_is_one_when_empty():
    client = _FakeApiClient(EvaluationListResponse(items=[], total=0, limit=20, offset=0))

    page = fetch_page(client, page_size=20)

    assert page.total_pages == 1


def test_build_rows_formats_expected_fields():
    record = _make_record("eval-1", status="revisar")

    rows = build_rows([record])

    assert rows == [
        {
            "id": "eval-1",
            "recebido_em": "2026-01-01T12:00:00+00:00",
            "modelo": "gpt-4o-mini",
            "status": "revisar",
            "quality_score": 0.4,
            "latency_ms": 420,
            "prompt": "prompt curto",
        }
    ]


def test_build_rows_truncates_long_prompt():
    long_prompt = "a" * 100
    record = _make_record("eval-1", prompt=long_prompt)

    rows = build_rows([record])

    assert len(rows[0]["prompt"]) == 80
    assert rows[0]["prompt"].endswith("…")


def test_build_rows_empty_list():
    assert build_rows([]) == []
