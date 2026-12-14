from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

VALID_PAYLOAD = {
    "prompt": "Qual é a capital da França?",
    "reference": "Paris",
    "model_response": "A capital da França é Paris.",
    "model_name": "gpt-4o-mini",
    "latency_ms": 420,
}


def test_receive_evaluation_returns_201_with_generated_id():
    response = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["id"]
    assert body["received_at"]
    assert body["prompt"] == VALID_PAYLOAD["prompt"]
    assert body["model_response"] == VALID_PAYLOAD["model_response"]


def test_receive_evaluation_with_invalid_payload_returns_422():
    invalid_payload = {**VALID_PAYLOAD, "latency_ms": -1}

    response = client.post("/webhooks/llm-evaluations", json=invalid_payload)

    assert response.status_code == 422


def test_each_request_currently_generates_a_different_id():
    # Reentregas do mesmo evento ainda não são deduplicadas — isso é
    # endereçado na etapa 1.4 (idempotência).
    first = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)
    second = client.post("/webhooks/llm-evaluations", json=VALID_PAYLOAD)

    assert first.json()["id"] != second.json()["id"]
