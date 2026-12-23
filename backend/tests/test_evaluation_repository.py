from datetime import datetime, timedelta, timezone

import pytest

from app.repositories.evaluation_repository import EvaluationRepository, InMemoryEvaluationRepository
from app.schemas.evaluation import EvaluationRecord


@pytest.fixture(params=["memory", "firestore"])
def repository(request) -> EvaluationRepository:
    """Testes de contrato: mesma suíte roda contra as duas implementações, pra
    garantir que elas se comportam igual (ordenação, filtros, idempotência).
    Pula o caso "firestore" quando o emulador não está disponível no ambiente
    (ver firestore_emulator em conftest.py)."""
    if request.param == "memory":
        return InMemoryEvaluationRepository()
    return request.getfixturevalue("firestore_repository")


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


def test_get_by_idempotency_key_returns_none_when_not_found(repository):
    assert repository.get_by_idempotency_key("unknown") is None


def test_save_then_get_by_idempotency_key_returns_the_record(repository):
    record = _make_record()

    repository.save(record)

    assert repository.get_by_idempotency_key("key-1") == record


def test_get_by_id_returns_none_when_not_found(repository):
    assert repository.get_by_id("unknown") is None


def test_save_then_get_by_id_returns_the_record(repository):
    record = _make_record()

    repository.save(record)

    assert repository.get_by_id("eval-1") == record


def test_list_returns_empty_when_no_records(repository):
    assert repository.list() == []


def test_list_orders_most_recent_first(repository):
    now = datetime.now(timezone.utc)
    oldest = _make_record(id="eval-1", idempotency_key="key-1", received_at=now - timedelta(minutes=2))
    middle = _make_record(id="eval-2", idempotency_key="key-2", received_at=now - timedelta(minutes=1))
    newest = _make_record(id="eval-3", idempotency_key="key-3", received_at=now)
    repository.save(oldest)
    repository.save(newest)
    repository.save(middle)

    result = repository.list()

    assert [record.id for record in result] == ["eval-3", "eval-2", "eval-1"]


def test_list_filters_by_status(repository):
    repository.save(_make_record(id="eval-1", idempotency_key="key-1", status="aprovado"))
    repository.save(_make_record(id="eval-2", idempotency_key="key-2", status="reprovado"))

    result = repository.list(status="reprovado")

    assert [record.id for record in result] == ["eval-2"]


def test_list_filters_by_received_from_and_received_to(repository):
    now = datetime.now(timezone.utc)
    repository.save(_make_record(id="eval-1", idempotency_key="key-1", received_at=now - timedelta(days=2)))
    repository.save(_make_record(id="eval-2", idempotency_key="key-2", received_at=now - timedelta(days=1)))
    repository.save(_make_record(id="eval-3", idempotency_key="key-3", received_at=now))

    result = repository.list(received_from=now - timedelta(days=1), received_to=now)

    assert [record.id for record in result] == ["eval-3", "eval-2"]


def test_list_applies_limit_and_offset(repository):
    now = datetime.now(timezone.utc)
    for i in range(5):
        repository.save(
            _make_record(id=f"eval-{i}", idempotency_key=f"key-{i}", received_at=now - timedelta(minutes=i))
        )

    result = repository.list(limit=2, offset=1)

    assert [record.id for record in result] == ["eval-1", "eval-2"]


def test_count_returns_zero_when_no_records(repository):
    assert repository.count() == 0


def test_count_ignores_limit_and_offset_matches_all_filtered(repository):
    repository.save(_make_record(id="eval-1", idempotency_key="key-1", status="aprovado"))
    repository.save(_make_record(id="eval-2", idempotency_key="key-2", status="reprovado"))
    repository.save(_make_record(id="eval-3", idempotency_key="key-3", status="reprovado"))

    assert repository.count() == 3
    assert repository.count(status="reprovado") == 2
    assert len(repository.list(status="reprovado", limit=1)) == 1
