import pytest
from pydantic import ValidationError

from app.schemas.evaluation import EvaluationWebhookPayload


def test_valid_payload_parses():
    payload = EvaluationWebhookPayload(
        prompt="Qual é a capital da França?",
        reference="Paris",
        model_response="A capital da França é Paris.",
        model_name="gpt-4o-mini",
        latency_ms=420,
    )

    assert payload.prompt == "Qual é a capital da França?"
    assert payload.reference == "Paris"
    assert payload.latency_ms == 420
    assert payload.metadata == {}


def test_reference_and_metadata_are_optional():
    payload = EvaluationWebhookPayload(
        prompt="Oi",
        model_response="Olá! Como posso ajudar?",
        model_name="gpt-4o-mini",
        latency_ms=100,
    )

    assert payload.reference is None
    assert payload.metadata == {}


@pytest.mark.parametrize(
    "missing_field",
    ["prompt", "model_response", "model_name", "latency_ms"],
)
def test_missing_required_field_raises(missing_field):
    base_payload = {
        "prompt": "Qual é a capital da França?",
        "model_response": "A capital da França é Paris.",
        "model_name": "gpt-4o-mini",
        "latency_ms": 420,
    }
    base_payload.pop(missing_field)

    with pytest.raises(ValidationError):
        EvaluationWebhookPayload(**base_payload)


def test_empty_prompt_raises():
    with pytest.raises(ValidationError):
        EvaluationWebhookPayload(
            prompt="",
            model_response="A capital da França é Paris.",
            model_name="gpt-4o-mini",
            latency_ms=420,
        )


def test_negative_latency_raises():
    with pytest.raises(ValidationError):
        EvaluationWebhookPayload(
            prompt="Qual é a capital da França?",
            model_response="A capital da França é Paris.",
            model_name="gpt-4o-mini",
            latency_ms=-1,
        )
