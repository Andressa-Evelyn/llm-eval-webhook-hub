import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_evaluation_repository
from app.main import app
from app.repositories.evaluation_repository import InMemoryEvaluationRepository

client = TestClient(app)

VALID_PAYLOAD = {
    "prompt": "Qual é a capital da França?",
    "reference": "Paris",
    "model_response": "A capital da França é Paris.",
    "model_name": "gpt-4o-mini",
    "latency_ms": 420,
}


@pytest.fixture(autouse=True)
def fresh_repository():
    repository = InMemoryEvaluationRepository()
    app.dependency_overrides[get_evaluation_repository] = lambda: repository
    yield
    app.dependency_overrides.pop(get_evaluation_repository, None)


def test_get_evaluation_returns_404_when_not_found():
    response = client.get("/evaluations/nao-existe")

    assert response.status_code == 404
    assert response.json() == {"detail": "Avaliação não encontrada"}


def test_get_evaluation_returns_the_saved_record():
    created = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD).json()

    response = client.get(f"/evaluations/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created
