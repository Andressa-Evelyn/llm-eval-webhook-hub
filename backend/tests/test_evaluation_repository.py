from datetime import datetime, timedelta, timezone

from app.repositories.evaluation_repository import InMemoryEvaluationRepository
from app.schemas.evaluation import EvaluationRecord


def _make_record(
    id: str = "eval-1",
    idempotency_key: str = "key-1",
    received_at: datetime | None = None,
    status: str = "aprovado",
) -> EvaluationRecord:
    return EvaluationRecord(
        id=id,
        received_at=received_at or datetime.now(timezone.utc),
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


def test_get_by_idempotency_key_returns_none_when_not_found():
    repository = InMemoryEvaluationRepository()

    assert repository.get_by_idempotency_key("unknown") is None


def test_save_then_get_by_idempotency_key_returns_the_record():
    repository = InMemoryEvaluationRepository()
    record = _make_record()

    repository.save(record)

    assert repository.get_by_idempotency_key("key-1") == record


def test_get_by_id_returns_none_when_not_found():
    repository = InMemoryEvaluationRepository()

    assert repository.get_by_id("unknown") is None


def test_save_then_get_by_id_returns_the_record():
    repository = InMemoryEvaluationRepository()
    record = _make_record()

    repository.save(record)

    assert repository.get_by_id("eval-1") == record


def test_list_returns_empty_when_no_records():
    repository = InMemoryEvaluationRepository()

    assert repository.list() == []


def test_list_orders_most_recent_first():
    repository = InMemoryEvaluationRepository()
    now = datetime.now(timezone.utc)
    oldest = _make_record(id="eval-1", idempotency_key="key-1", received_at=now - timedelta(minutes=2))
    middle = _make_record(id="eval-2", idempotency_key="key-2", received_at=now - timedelta(minutes=1))
    newest = _make_record(id="eval-3", idempotency_key="key-3", received_at=now)
    repository.save(oldest)
    repository.save(newest)
    repository.save(middle)

    result = repository.list()

    assert [record.id for record in result] == ["eval-3", "eval-2", "eval-1"]


def test_list_filters_by_status():
    repository = InMemoryEvaluationRepository()
    repository.save(_make_record(id="eval-1", idempotency_key="key-1", status="aprovado"))
    repository.save(_make_record(id="eval-2", idempotency_key="key-2", status="reprovado"))

    result = repository.list(status="reprovado")

    assert [record.id for record in result] == ["eval-2"]


def test_list_filters_by_received_from_and_received_to():
    repository = InMemoryEvaluationRepository()
    now = datetime.now(timezone.utc)
    repository.save(_make_record(id="eval-1", idempotency_key="key-1", received_at=now - timedelta(days=2)))
    repository.save(_make_record(id="eval-2", idempotency_key="key-2", received_at=now - timedelta(days=1)))
    repository.save(_make_record(id="eval-3", idempotency_key="key-3", received_at=now))

    result = repository.list(received_from=now - timedelta(days=1), received_to=now)

    assert [record.id for record in result] == ["eval-3", "eval-2"]


def test_list_applies_limit_and_offset():
    repository = InMemoryEvaluationRepository()
    now = datetime.now(timezone.utc)
    for i in range(5):
        repository.save(
            _make_record(id=f"eval-{i}", idempotency_key=f"key-{i}", received_at=now - timedelta(minutes=i))
        )

    result = repository.list(limit=2, offset=1)

    assert [record.id for record in result] == ["eval-1", "eval-2"]


def test_count_returns_zero_when_no_records():
    repository = InMemoryEvaluationRepository()

    assert repository.count() == 0


def test_count_ignores_limit_and_offset_matches_all_filtered():
    repository = InMemoryEvaluationRepository()
    repository.save(_make_record(id="eval-1", idempotency_key="key-1", status="aprovado"))
    repository.save(_make_record(id="eval-2", idempotency_key="key-2", status="reprovado"))
    repository.save(_make_record(id="eval-3", idempotency_key="key-3", status="reprovado"))

    assert repository.count() == 3
    assert repository.count(status="reprovado") == 2
    assert len(repository.list(status="reprovado", limit=1)) == 1
