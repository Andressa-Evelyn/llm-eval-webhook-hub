from abc import ABC, abstractmethod
from datetime import datetime
from typing import Literal

from app.schemas.evaluation import EvaluationRecord


class EvaluationRepository(ABC):
    """Contrato de persistência para avaliações recebidas via webhook.

    A implementação em memória é usada em testes e enquanto o Firestore não
    entra (etapa 4 — Persistência real). Qualquer código que dependa deste
    contrato continua funcionando quando a implementação for trocada.
    """

    @abstractmethod
    def get_by_idempotency_key(self, key: str) -> EvaluationRecord | None: ...

    @abstractmethod
    def get_by_id(self, id: str) -> EvaluationRecord | None: ...

    @abstractmethod
    def list(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvaluationRecord]: ...

    @abstractmethod
    def count(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
    ) -> int: ...

    @abstractmethod
    def save(self, record: EvaluationRecord) -> None: ...


class InMemoryEvaluationRepository(EvaluationRepository):
    """Guarda os registros num dicionário em memória (não sobrevive a um restart)."""

    def __init__(self) -> None:
        self._records: dict[str, EvaluationRecord] = {}
        self._idempotency_index: dict[str, str] = {}

    def get_by_idempotency_key(self, key: str) -> EvaluationRecord | None:
        record_id = self._idempotency_index.get(key)
        if record_id is None:
            return None
        return self._records[record_id]

    def get_by_id(self, id: str) -> EvaluationRecord | None:
        return self._records.get(id)

    def _filtered(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None,
        received_from: datetime | None,
        received_to: datetime | None,
    ) -> list[EvaluationRecord]:
        records = sorted(self._records.values(), key=lambda record: record.received_at, reverse=True)

        if status is not None:
            records = [record for record in records if record.status == status]
        if received_from is not None:
            records = [record for record in records if record.received_at >= received_from]
        if received_to is not None:
            records = [record for record in records if record.received_at <= received_to]

        return records

    def list(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvaluationRecord]:
        records = self._filtered(status, received_from, received_to)
        return records[offset : offset + limit]

    def count(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
    ) -> int:
        return len(self._filtered(status, received_from, received_to))

    def save(self, record: EvaluationRecord) -> None:
        self._records[record.id] = record
        self._idempotency_index[record.idempotency_key] = record.id
