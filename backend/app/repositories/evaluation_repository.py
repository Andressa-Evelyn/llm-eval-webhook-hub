from abc import ABC, abstractmethod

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

    def save(self, record: EvaluationRecord) -> None:
        self._records[record.id] = record
        self._idempotency_index[record.idempotency_key] = record.id
