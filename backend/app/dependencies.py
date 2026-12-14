from app.repositories.evaluation_repository import EvaluationRepository, InMemoryEvaluationRepository

_evaluation_repository: EvaluationRepository = InMemoryEvaluationRepository()


def get_evaluation_repository() -> EvaluationRepository:
    return _evaluation_repository
