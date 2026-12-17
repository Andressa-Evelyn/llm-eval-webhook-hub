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
    # Cada teste recebe seu próprio repositório em memória, via override da
    # dependência do FastAPI, para não vazar estado entre testes. A instância
    # é criada uma vez aqui e reaproveitada a cada chamada dentro do teste —
    # se a lambda criasse uma nova a cada resolução, nunca haveria dedup.
    repository = InMemoryEvaluationRepository()
    app.dependency_overrides[get_evaluation_repository] = lambda: repository
    yield
    app.dependency_overrides.pop(get_evaluation_repository, None)


def test_receive_evaluation_returns_201_with_generated_id():
    response = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["id"]
    assert body["received_at"]
    assert body["idempotency_key"]
    assert body["prompt"] == VALID_PAYLOAD["prompt"]
    assert body["model_response"] == VALID_PAYLOAD["model_response"]


def test_receive_evaluation_runs_pipeline_and_returns_classification():
    # Referência igual à resposta → similaridade máxima, garante "aprovado"
    # independente dos thresholds (o foco aqui é testar a integração, não as
    # regras de classificação em si — isso já está coberto em test_classification.py).
    payload = {**VALID_PAYLOAD, "reference": VALID_PAYLOAD["model_response"]}
    response = client.post("/webhooks/llm-evaluations", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "aprovado"
    assert body["quality_score"] == pytest.approx(1.0)
    assert body["classification_reason"]
    check_names = {check["name"] for check in body["objective_checks"]}
    assert check_names == {
        "not_empty",
        "size_limit",
        "latency_sla",
        "expected_format",
        "forbidden_patterns",
    }
    assert all(check["passed"] for check in body["objective_checks"])


def test_receive_evaluation_with_forbidden_pattern_is_reprovado():
    payload = {**VALID_PAYLOAD, "model_response": "Error: something went wrong"}

    response = client.post("/webhooks/llm-evaluations", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "reprovado"
    assert any(
        check["name"] == "forbidden_patterns" and not check["passed"]
        for check in body["objective_checks"]
    )


def test_failed_objective_check_skips_quality_evaluation(monkeypatch):
    # Checagem objetiva já falhou → não faz sentido calcular similaridade,
    # então evaluate_quality nem deveria ser chamado.
    def fail_if_called(*args, **kwargs):
        raise AssertionError("evaluate_quality não deveria ser chamado quando uma checagem falhou")

    monkeypatch.setattr("app.evaluation.pipeline.evaluate_quality", fail_if_called)
    payload = {**VALID_PAYLOAD, "model_response": "Error: something went wrong"}

    response = client.post("/webhooks/llm-evaluations", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "reprovado"
    assert body["quality_score"] is None


def test_reprovado_evaluation_triggers_critical_alert(monkeypatch):
    calls = []
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://discord.example/webhook")
    monkeypatch.setattr(
        "app.alerts.httpx.post",
        lambda url, json=None, timeout=None: calls.append({"url": url, "json": json}),
    )
    payload = {**VALID_PAYLOAD, "model_response": "Error: something went wrong"}

    response = client.post("/webhooks/llm-evaluations", json=payload)

    assert response.status_code == 201
    assert len(calls) == 1
    assert calls[0]["url"] == "https://discord.example/webhook"
    assert calls[0]["json"]["status"] == "reprovado"


def test_aprovado_evaluation_does_not_trigger_alert(monkeypatch):
    calls = []
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://discord.example/webhook")
    monkeypatch.setattr(
        "app.alerts.httpx.post",
        lambda url, json=None, timeout=None: calls.append({"url": url, "json": json}),
    )
    payload = {**VALID_PAYLOAD, "reference": VALID_PAYLOAD["model_response"]}

    response = client.post("/webhooks/llm-evaluations", json=payload)

    assert response.status_code == 201
    assert calls == []


def test_receive_evaluation_with_invalid_payload_returns_422():
    invalid_payload = {**VALID_PAYLOAD, "latency_ms": -1}

    response = client.post("/webhooks/llm-evaluations", json=invalid_payload)

    assert response.status_code == 422


def test_same_payload_without_header_is_deduplicated_by_content_hash():
    first = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)
    second = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]


def test_different_payload_without_header_is_not_deduplicated():
    different_payload = {**VALID_PAYLOAD, "model_response": "Resposta completamente diferente."}

    first = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)
    second = client.post("/webhooks/llm-evaluations", json=different_payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]


def test_same_idempotency_key_header_deduplicates_even_with_different_payload():
    headers = {"Idempotency-Key": "retry-abc123"}
    different_payload = {**VALID_PAYLOAD, "model_response": "Resposta completamente diferente."}

    first = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD, headers=headers)
    second = client.post("/webhooks/llm-evaluations", json=different_payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    # A resposta reentregue é a que foi salva originalmente, não a nova.
    assert second.json()["model_response"] == VALID_PAYLOAD["model_response"]
