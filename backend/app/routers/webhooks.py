import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, status

from app.schemas.evaluation import EvaluationRecord, EvaluationWebhookPayload

router = APIRouter()

# Armazenamento provisório em memória — será substituído por um repositório
# formal (com checagem de idempotência) nas etapas 1.4 e 1.5.
_received_evaluations: dict[str, EvaluationRecord] = {}


@router.post(
    "/webhooks/llm-evaluations",
    status_code=status.HTTP_201_CREATED,
    response_model=EvaluationRecord,
)
def receive_evaluation(payload: EvaluationWebhookPayload) -> EvaluationRecord:
    record = EvaluationRecord(
        id=str(uuid.uuid4()),
        received_at=datetime.now(timezone.utc),
        **payload.model_dump(),
    )
    _received_evaluations[record.id] = record
    return record
