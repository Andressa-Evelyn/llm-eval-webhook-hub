from datetime import datetime, timezone

from app.repositories.evaluation_repository import InMemoryEvaluationRepository
from app.schemas.evaluation import EvaluationRecord


def _make_record(idempotency_key: str = "key-1") -> EvaluationRecord:
    return EvaluationRecord(
        id="eval-1",
        received_at=datetime.now(timezone.utc),
        idempotency_key=idempotency_key,
        prompt="Qual é a capital da França?",
        model_response="A capital da França é Paris.",
        model_name="gpt-4o-mini",
        latency_ms=420,
        status="aprovado",
        quality_score=1.0,
        objective_checks=[],
        classification_reason="teste",
    )


def test_get_by_idempotency_key_returns_none_when_not_found():
    repository = InMemoryEvaluationRepository()

    assert repository.get_by_idempotency_key("unknown") is None


def test_save_then_get_by_idempotency_key_returns_the_record():
    repository = InMemoryEvaluationRepository()
    record = _make_record()

    repository.save(record)

    assert repository.get_by_idempotency_key("key-1") == record
