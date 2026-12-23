import os

from app.repositories.evaluation_repository import EvaluationRepository, InMemoryEvaluationRepository
from app.repositories.firestore_evaluation_repository import FirestoreEvaluationRepository


def _build_evaluation_repository() -> EvaluationRepository:
    """Escolhe a implementação por configuração (etapa 4.5): com
    FIRESTORE_PROJECT_ID setada, usa o Firestore (produção); sem ela, memória
    — mantém o comportamento atual nos testes (que sobrescrevem esta
    dependência de qualquer forma) e em dev local sem credenciais."""
    project_id = os.environ.get("FIRESTORE_PROJECT_ID")
    if not project_id:
        return InMemoryEvaluationRepository()

    from google.cloud import firestore

    return FirestoreEvaluationRepository(client=firestore.Client(project=project_id))


_evaluation_repository: EvaluationRepository = _build_evaluation_repository()


def get_evaluation_repository() -> EvaluationRepository:
    return _evaluation_repository
