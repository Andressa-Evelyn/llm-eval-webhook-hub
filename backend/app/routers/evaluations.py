from datetime import date, datetime, time, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.alerts import send_critical_alert
from app.dependencies import get_evaluation_repository
from app.evaluation.pipeline import run_pipeline
from app.repositories.evaluation_repository import EvaluationRepository
from app.schemas.evaluation import (
    EvaluationCheckDetail,
    EvaluationListResponse,
    EvaluationRecord,
    EvaluationWebhookPayload,
)

router = APIRouter()


@router.get("/evaluations", response_model=EvaluationListResponse)
def list_evaluations(
    status: Literal["aprovado", "revisar", "reprovado"] | None = None,
    received_from: date | None = None,
    received_to: date | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repository: EvaluationRepository = Depends(get_evaluation_repository),
) -> EvaluationListResponse:
    # received_from/received_to chegam como data (sem hora); viram o início e o
    # fim do dia em UTC pra cobrir o dia inteiro ao filtrar received_at.
    received_from_dt = (
        datetime.combine(received_from, time.min, tzinfo=timezone.utc) if received_from else None
    )
    received_to_dt = datetime.combine(received_to, time.max, tzinfo=timezone.utc) if received_to else None

    items = repository.list(
        status=status,
        received_from=received_from_dt,
        received_to=received_to_dt,
        limit=limit,
        offset=offset,
    )
    total = repository.count(status=status, received_from=received_from_dt, received_to=received_to_dt)

    return EvaluationListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/evaluations/{id}", response_model=EvaluationRecord)
def get_evaluation(
    id: str,
    repository: EvaluationRepository = Depends(get_evaluation_repository),
) -> EvaluationRecord:
    record = repository.get_by_id(id)
    if record is None:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada")
    return record


@router.post("/evaluations/{id}/reprocess", response_model=EvaluationRecord)
def reprocess_evaluation(
    id: str,
    repository: EvaluationRepository = Depends(get_evaluation_repository),
) -> EvaluationRecord:
    record = repository.get_by_id(id)
    if record is None:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada")

    # Reconstrói o payload original a partir do que foi salvo, pra rodar o
    # mesmo pipeline da etapa 2 em cima dele (sem duplicar a lógica).
    payload = EvaluationWebhookPayload(
        prompt=record.prompt,
        reference=record.reference,
        model_response=record.model_response,
        model_name=record.model_name,
        latency_ms=record.latency_ms,
        expected_format=record.expected_format,
        metadata=record.metadata,
    )
    pipeline_result = run_pipeline(payload)

    updated_record = record.model_copy(
        update={
            "status": pipeline_result.classification.status,
            "quality_score": pipeline_result.quality.score if pipeline_result.quality is not None else None,
            "objective_checks": [
                EvaluationCheckDetail(name=check.name, passed=check.passed, reason=check.reason)
                for check in pipeline_result.objective_checks
            ],
            "classification_reason": pipeline_result.classification.reason,
        }
    )
    repository.save(updated_record)
    send_critical_alert(updated_record)
    return updated_record
