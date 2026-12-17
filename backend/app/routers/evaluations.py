from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_evaluation_repository
from app.repositories.evaluation_repository import EvaluationRepository
from app.schemas.evaluation import EvaluationRecord

router = APIRouter()


@router.get("/evaluations/{id}", response_model=EvaluationRecord)
def get_evaluation(
    id: str,
    repository: EvaluationRepository = Depends(get_evaluation_repository),
) -> EvaluationRecord:
    record = repository.get_by_id(id)
    if record is None:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada")
    return record
