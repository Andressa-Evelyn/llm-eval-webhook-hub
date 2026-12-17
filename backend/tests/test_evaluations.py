from datetime import datetime, timezone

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


def test_list_evaluations_returns_empty_when_no_records():
    response = client.get("/evaluations")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}


def test_list_evaluations_returns_most_recent_first():
    first = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD).json()
    second_payload = {**VALID_PAYLOAD, "model_response": "Resposta diferente."}
    second = client.post("/webhooks/llm-evaluations", json=second_payload).json()

    response = client.get("/evaluations")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [second["id"], first["id"]]


def test_list_evaluations_filters_by_status():
    client.post("/webhooks/llm-evaluations", json={**VALID_PAYLOAD, "reference": VALID_PAYLOAD["model_response"]})
    client.post(
        "/webhooks/llm-evaluations",
        json={**VALID_PAYLOAD, "model_response": "Error: something went wrong"},
    )

    response = client.get("/evaluations", params={"status": "reprovado"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["status"] == "reprovado"


def test_list_evaluations_filters_by_received_from_and_received_to():
    client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)
    today = datetime.now(timezone.utc).date().isoformat()

    response = client.get("/evaluations", params={"received_from": today, "received_to": today})
    far_past_response = client.get("/evaluations", params={"received_to": "2000-01-01"})

    assert response.json()["total"] == 1
    assert far_past_response.json()["total"] == 0


def test_reprocess_evaluation_returns_404_when_not_found():
    response = client.post("/evaluations/nao-existe/reprocess")

    assert response.status_code == 404
    assert response.json() == {"detail": "Avaliação não encontrada"}


def test_reprocess_evaluation_recomputes_classification():
    # Cria como reprovado (padrão proibido) e depois reprocessa com a mesma
    # resposta: a classificação deve ser recalculada e continuar reprovado,
    # mas vinda do pipeline reexecutado, não do valor salvo originalmente.
    payload = {**VALID_PAYLOAD, "model_response": "Error: something went wrong"}
    created = client.post("/webhooks/llm-evaluations", json=payload).json()
    assert created["status"] == "reprovado"

    response = client.post(f"/evaluations/{created['id']}/reprocess")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["status"] == "reprovado"
    assert any(
        check["name"] == "forbidden_patterns" and not check["passed"] for check in body["objective_checks"]
    )


def test_reprocess_evaluation_persists_the_updated_record():
    payload = {**VALID_PAYLOAD, "reference": VALID_PAYLOAD["model_response"]}
    created = client.post("/webhooks/llm-evaluations", json=payload).json()

    client.post(f"/evaluations/{created['id']}/reprocess")
    fetched = client.get(f"/evaluations/{created['id']}")

    assert fetched.status_code == 200
    assert fetched.json()["status"] == "aprovado"


def test_reprocess_evaluation_keeps_id_and_received_at():
    created = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD).json()

    response = client.post(f"/evaluations/{created['id']}/reprocess")

    body = response.json()
    assert body["id"] == created["id"]
    assert body["received_at"] == created["received_at"]
    assert body["idempotency_key"] == created["idempotency_key"]


def test_reprocess_evaluation_triggers_critical_alert_when_reprovado(monkeypatch):
    calls = []
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://discord.example/webhook")
    monkeypatch.setattr(
        "app.alerts.httpx.post",
        lambda url, json=None, timeout=None: calls.append({"url": url, "json": json}),
    )
    payload = {**VALID_PAYLOAD, "model_response": "Error: something went wrong"}
    created = client.post("/webhooks/llm-evaluations", json=payload).json()
    # O POST original já alertou uma vez; limpa pra checar só o alerta do reprocess.
    calls.clear()

    response = client.post(f"/evaluations/{created['id']}/reprocess")

    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0]["json"]["status"] == "reprovado"


def test_reprocess_evaluation_does_not_trigger_alert_when_aprovado(monkeypatch):
    calls = []
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://discord.example/webhook")
    monkeypatch.setattr(
        "app.alerts.httpx.post",
        lambda url, json=None, timeout=None: calls.append({"url": url, "json": json}),
    )
    payload = {**VALID_PAYLOAD, "reference": VALID_PAYLOAD["model_response"]}
    created = client.post("/webhooks/llm-evaluations", json=payload).json()
    calls.clear()

    response = client.post(f"/evaluations/{created['id']}/reprocess")

    assert response.status_code == 200
    assert calls == []


def test_list_evaluations_applies_limit_and_offset():
    for i in range(3):
        client.post(
            "/webhooks/llm-evaluations",
            json={**VALID_PAYLOAD, "model_response": f"Resposta {i}."},
        )

    response = client.get("/evaluations", params={"limit": 1, "offset": 1})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert len(body["items"]) == 1
