import hashlib
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Header, Response, status

from app.schemas.evaluation import EvaluationRecord, EvaluationWebhookPayload

router = APIRouter()

# Armazenamento provisório em memória — será substituído por um repositório
# formal na etapa 1.5.
_received_evaluations: dict[str, EvaluationRecord] = {}
_idempotency_index: dict[str, str] = {}  # idempotency_key -> id do registro


def _compute_content_hash(payload: EvaluationWebhookPayload) -> str:
    canonical = json.dumps(payload.model_dump(), sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@router.post("/webhooks/llm-evaluations", response_model=EvaluationRecord)
def receive_evaluation(
    payload: EvaluationWebhookPayload,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> EvaluationRecord:
    # Sem header explícito, dois corpos idênticos devem ser tratados como o
    # mesmo evento — por isso o hash do conteúdo é usado como fallback.
    key = idempotency_key or _compute_content_hash(payload)

    existing_id = _idempotency_index.get(key)
    if existing_id is not None:
        response.status_code = status.HTTP_200_OK
        return _received_evaluations[existing_id]

    record = EvaluationRecord(
        id=str(uuid.uuid4()),
        received_at=datetime.now(timezone.utc),
        idempotency_key=key,
        **payload.model_dump(),
    )
    _received_evaluations[record.id] = record
    _idempotency_index[key] = record.id

    response.status_code = status.HTTP_201_CREATED
    return record
