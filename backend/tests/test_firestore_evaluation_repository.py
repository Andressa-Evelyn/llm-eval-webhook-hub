from datetime import datetime, timezone

from app.schemas.evaluation import EvaluationRecord


def _make_record(
    id: str = "eval-1",
    idempotency_key: str = "key-1",
    status: str = "aprovado",
) -> EvaluationRecord:
    return EvaluationRecord(
        id=id,
        received_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        idempotency_key=idempotency_key,
        prompt="Qual é a capital da França?",
        model_response="A capital da França é Paris.",
        model_name="gpt-4o-mini",
        latency_ms=420,
        status=status,
        quality_score=1.0,
        objective_checks=[],
        classification_reason="teste",
    )


def test_get_by_id_returns_none_when_not_found(firestore_repository):
    assert firestore_repository.get_by_id("unknown") is None


def test_save_then_get_by_id_roundtrips_the_record(firestore_repository):
    record = _make_record()

    firestore_repository.save(record)

    assert firestore_repository.get_by_id("eval-1") == record


def test_save_then_get_by_idempotency_key_roundtrips_the_record(firestore_repository):
    record = _make_record()

    firestore_repository.save(record)

    assert firestore_repository.get_by_idempotency_key("key-1") == record


def test_list_filters_by_status(firestore_repository):
    firestore_repository.save(_make_record(id="eval-aprovado", idempotency_key="k1", status="aprovado"))
    firestore_repository.save(_make_record(id="eval-reprovado", idempotency_key="k2", status="reprovado"))

    results = firestore_repository.list(status="reprovado")

    assert [record.id for record in results] == ["eval-reprovado"]


def test_count_matches_number_of_saved_records(firestore_repository):
    firestore_repository.save(_make_record(id="eval-1", idempotency_key="k1"))
    firestore_repository.save(_make_record(id="eval-2", idempotency_key="k2"))

    assert firestore_repository.count() == 2
