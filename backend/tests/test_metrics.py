from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_metrics_endpoint_exposes_prometheus_format():
    client.get("/health")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds" in response.text


def test_metrics_endpoint_exposes_evaluation_status_counter():
    client.post(
        "/webhooks/llm-evaluations",
        json={
            "prompt": "Qual é a capital da França?",
            "reference": "Paris",
            "model_response": "A capital da França é Paris.",
            "model_name": "gpt-4o-mini",
            "latency_ms": 420,
        },
    )

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "evaluation_status_total" in response.text
