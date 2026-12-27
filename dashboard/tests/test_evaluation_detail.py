from datetime import datetime, timezone

from app.schemas.evaluation import EvaluationCheckDetail, EvaluationRecord
from evaluation_detail import load_detail, reprocess


def _make_record(id: str = "eval-1", status: str = "aprovado") -> EvaluationRecord:
    return EvaluationRecord(
        id=id,
        received_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        idempotency_key=f"key-{id}",
        prompt="Qual é a capital da França?",
        reference="Paris",
        model_response="A capital da França é Paris.",
        model_name="gpt-4o-mini",
        latency_ms=420,
        status=status,
        quality_score=1.0 if status == "aprovado" else None,
        objective_checks=[
            EvaluationCheckDetail(name="not_empty", passed=True, reason="Resposta não vazia"),
            EvaluationCheckDetail(name="size_limit", passed=False, reason="Resposta longa demais"),
        ],
        classification_reason="motivo qualquer",
    )


class _FakeApiClient:
    """Dublê de EvaluationApiClient — o HTTP de verdade já é coberto em
    test_api_client.py; aqui só verificamos que o id certo é repassado e que
    a resposta vira EvaluationDetail."""

    def __init__(self, record: EvaluationRecord) -> None:
        self._record = record
        self.get_calls: list[str] = []
        self.reprocess_calls: list[str] = []

    def get_evaluation(self, id: str) -> EvaluationRecord:
        self.get_calls.append(id)
        return self._record

    def reprocess_evaluation(self, id: str) -> EvaluationRecord:
        self.reprocess_calls.append(id)
        return self._record


def test_load_detail_fetches_by_id_and_wraps_record():
    record = _make_record("eval-1")
    client = _FakeApiClient(record)

    detail = load_detail(client, "eval-1")

    assert client.get_calls == ["eval-1"]
    assert detail.record is record


def test_reprocess_calls_reprocess_endpoint_and_wraps_updated_record():
    record = _make_record("eval-1", status="revisar")
    client = _FakeApiClient(record)

    detail = reprocess(client, "eval-1")

    assert client.reprocess_calls == ["eval-1"]
    assert detail.record.status == "revisar"


def test_objective_checks_rows_formats_each_check():
    detail = load_detail(_FakeApiClient(_make_record()), "eval-1")

    rows = detail.objective_checks_rows

    assert rows == [
        {"checagem": "not_empty", "passou": True, "motivo": "Resposta não vazia"},
        {"checagem": "size_limit", "passou": False, "motivo": "Resposta longa demais"},
    ]


def test_objective_checks_rows_empty_when_no_checks():
    record = _make_record()
    record.objective_checks = []
    detail = load_detail(_FakeApiClient(record), "eval-1")

    assert detail.objective_checks_rows == []
