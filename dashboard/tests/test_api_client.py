from datetime import date

import httpx
import pytest

from api_client import EvaluationApiClient


def _record_payload(id: str = "eval-1", status: str = "aprovado") -> dict:
    return {
        "id": id,
        "received_at": "2026-01-01T12:00:00Z",
        "idempotency_key": "key-1",
        "prompt": "Qual é a capital da França?",
        "reference": None,
        "model_response": "A capital da França é Paris.",
        "model_name": "gpt-4o-mini",
        "latency_ms": 420,
        "expected_format": "text",
        "metadata": {},
        "status": status,
        "quality_score": 1.0,
        "objective_checks": [],
        "classification_reason": "ok",
    }


def test_list_evaluations_parses_response_into_pydantic_models():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/evaluations"
        assert dict(request.url.params) == {"limit": "50", "offset": "0", "status": "reprovado"}
        return httpx.Response(
            200,
            json={
                "items": [_record_payload(status="reprovado")],
                "total": 1,
                "limit": 50,
                "offset": 0,
            },
        )

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    result = client.list_evaluations(status="reprovado")

    assert result.total == 1
    assert result.items[0].id == "eval-1"
    assert result.items[0].status == "reprovado"


def test_list_evaluations_sends_date_filters_as_iso_dates():
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, json={"items": [], "total": 0, "limit": 50, "offset": 0})

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    client.list_evaluations(received_from=date(2026, 1, 1), received_to=date(2026, 1, 1))

    assert captured_params["received_from"] == "2026-01-01"
    assert captured_params["received_to"] == "2026-01-01"


def test_list_evaluations_without_filters_omits_status_param():
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, json={"items": [], "total": 0, "limit": 50, "offset": 0})

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    client.list_evaluations()

    assert captured_params == {"limit": "50", "offset": "0"}


def test_list_evaluations_raises_on_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    with pytest.raises(httpx.HTTPStatusError):
        client.list_evaluations()


def test_get_evaluation_parses_response_into_pydantic_model():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/evaluations/eval-1"
        assert request.method == "GET"
        return httpx.Response(200, json=_record_payload())

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    result = client.get_evaluation("eval-1")

    assert result.id == "eval-1"
    assert result.status == "aprovado"


def test_get_evaluation_raises_on_not_found():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Avaliação não encontrada"})

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    with pytest.raises(httpx.HTTPStatusError):
        client.get_evaluation("missing")


def test_reprocess_evaluation_sends_post_and_parses_updated_record():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/evaluations/eval-1/reprocess"
        assert request.method == "POST"
        return httpx.Response(200, json=_record_payload(status="revisar"))

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    result = client.reprocess_evaluation("eval-1")

    assert result.id == "eval-1"
    assert result.status == "revisar"


def test_reprocess_evaluation_raises_on_not_found():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Avaliação não encontrada"})

    client = EvaluationApiClient(base_url="http://backend.test", transport=httpx.MockTransport(handler))

    with pytest.raises(httpx.HTTPStatusError):
        client.reprocess_evaluation("missing")


def test_base_url_defaults_to_env_var(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "http://example.test")

    client = EvaluationApiClient()

    assert client.base_url == "http://example.test"


def test_base_url_defaults_to_localhost_without_env_var(monkeypatch):
    monkeypatch.delenv("API_BASE_URL", raising=False)

    client = EvaluationApiClient()

    assert client.base_url == "http://localhost:8080"
