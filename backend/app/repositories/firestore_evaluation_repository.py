from datetime import datetime
from typing import Literal

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.repositories.evaluation_repository import EvaluationRepository
from app.schemas.evaluation import EvaluationRecord


class FirestoreEvaluationRepository(EvaluationRepository):
    """Implementação do contrato usando o Firestore como armazenamento.

    Pensada para rodar tanto contra o Firestore real (Cloud Run) quanto contra o
    emulador oficial (via env var FIRESTORE_EMULATOR_HOST, configurado fora
    desta classe) — o client não muda, só o endpoint que ele acessa.
    """

    def __init__(self, client: firestore.Client | None = None, collection_name: str = "evaluations") -> None:
        self._client = client or firestore.Client()
        self._collection = self._client.collection(collection_name)

    def get_by_idempotency_key(self, key: str) -> EvaluationRecord | None:
        query = self._collection.where(filter=FieldFilter("idempotency_key", "==", key)).limit(1)
        docs = list(query.stream())
        if not docs:
            return None
        return self._to_record(docs[0])

    def get_by_id(self, id: str) -> EvaluationRecord | None:
        doc = self._collection.document(id).get()
        if not doc.exists:
            return None
        return self._to_record(doc)

    def _filtered_query(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None,
        received_from: datetime | None,
        received_to: datetime | None,
    ) -> firestore.Query:
        query: firestore.Query = self._collection
        if status is not None:
            query = query.where(filter=FieldFilter("status", "==", status))
        if received_from is not None:
            query = query.where(filter=FieldFilter("received_at", ">=", received_from))
        if received_to is not None:
            query = query.where(filter=FieldFilter("received_at", "<=", received_to))
        return query

    def list(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvaluationRecord]:
        query = self._filtered_query(status, received_from, received_to)
        query = query.order_by("received_at", direction=firestore.Query.DESCENDING)
        query = query.offset(offset).limit(limit)
        return [self._to_record(doc) for doc in query.stream()]

    def count(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: datetime | None = None,
        received_to: datetime | None = None,
    ) -> int:
        query = self._filtered_query(status, received_from, received_to)
        result = query.count().get()
        return int(result[0][0].value)

    def save(self, record: EvaluationRecord) -> None:
        self._collection.document(record.id).set(record.model_dump(mode="python"))

    def _to_record(self, doc: firestore.DocumentSnapshot) -> EvaluationRecord:
        return EvaluationRecord.model_validate(doc.to_dict())
