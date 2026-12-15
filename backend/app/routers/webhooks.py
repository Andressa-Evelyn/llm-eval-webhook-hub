import hashlib
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, Response, status

from app.alerts import send_critical_alert
from app.dependencies import get_evaluation_repository
from app.evaluation.checks import run_objective_checks
from app.evaluation.classification import classify
from app.evaluation.quality import evaluate_quality
from app.repositories.evaluation_repository import EvaluationRepository
from app.schemas.evaluation import EvaluationCheckDetail, EvaluationRecord, EvaluationWebhookPayload

router = APIRouter()


def _compute_content_hash(payload: EvaluationWebhookPayload) -> str:
    canonical = json.dumps(payload.model_dump(), sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@router.post("/webhooks/llm-evaluations", response_model=EvaluationRecord)
def receive_evaluation(
    payload: EvaluationWebhookPayload,
    response: Response,
    repository: EvaluationRepository = Depends(get_evaluation_repository),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> EvaluationRecord:
    # Sem header explícito, dois corpos idênticos devem ser tratados como o
    # mesmo evento — por isso o hash do conteúdo é usado como fallback.
    key = idempotency_key or _compute_content_hash(payload)

    existing = repository.get_by_idempotency_key(key)
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return existing

    objective_results = run_objective_checks(payload)
    any_check_failed = any(not check.passed for check in objective_results)

    # Se alguma checagem objetiva já falhou, o resultado é reprovado de
    # qualquer forma — não faz sentido gastar o cálculo de similaridade.
    quality_result = None if any_check_failed else evaluate_quality(payload)
    classification = classify(objective_results, quality_result)

    record = EvaluationRecord(
        id=str(uuid.uuid4()),
        received_at=datetime.now(timezone.utc),
        idempotency_key=key,
        status=classification.status,
        quality_score=quality_result.score if quality_result is not None else None,
        objective_checks=[
            EvaluationCheckDetail(name=check.name, passed=check.passed, reason=check.reason)
            for check in objective_results
        ],
        classification_reason=classification.reason,
        **payload.model_dump(),
    )
    repository.save(record)
    send_critical_alert(record)

    response.status_code = status.HTTP_201_CREATED
    return record
