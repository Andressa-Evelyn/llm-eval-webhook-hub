import pytest

from app.evaluation.quality import evaluate_quality
from app.schemas.evaluation import EvaluationWebhookPayload


def _payload(**overrides) -> EvaluationWebhookPayload:
    base = dict(
        prompt="Qual é a capital da França?",
        reference="Paris",
        model_response="Paris",
        model_name="gpt-4o-mini",
        latency_ms=420,
    )
    base.update(overrides)
    return EvaluationWebhookPayload(**base)


def test_identical_response_and_reference_scores_high():
    result = evaluate_quality(_payload(reference="A capital da França é Paris.", model_response="A capital da França é Paris."))
    assert result.similarity == pytest.approx(1.0)
    assert result.score == pytest.approx(1.0)
    assert result.has_repetition is False
    assert result.has_evasion is False


def test_unrelated_response_scores_low():
    result = evaluate_quality(
        _payload(
            reference="A capital da França é Paris.",
            model_response="Gatos são mamíferos que gostam de dormir bastante.",
        )
    )
    assert result.similarity is not None
    assert result.similarity < 0.5
    assert result.score == pytest.approx(result.similarity)


def test_missing_reference_has_no_similarity_but_neutral_base_score():
    result = evaluate_quality(_payload(reference=None, model_response="Resposta qualquer."))
    assert result.similarity is None
    assert result.score == pytest.approx(1.0)
    assert "sem referência" in result.reason


def test_blank_reference_is_treated_as_missing():
    result = evaluate_quality(_payload(reference="   ", model_response="Resposta qualquer."))
    assert result.similarity is None


def test_repetition_is_detected_and_penalized():
    repeated = "o sistema falhou de novo o sistema falhou de novo o sistema falhou de novo"
    result = evaluate_quality(_payload(reference=None, model_response=repeated))
    assert result.has_repetition is True
    assert result.score == pytest.approx(0.5)


def test_short_response_is_not_flagged_as_repetition():
    result = evaluate_quality(_payload(reference=None, model_response="Paris é a capital."))
    assert result.has_repetition is False


@pytest.mark.parametrize(
    "evasive_response",
    [
        "Desculpe, não posso ajudar com isso.",
        "Como um modelo de linguagem, não tenho opiniões.",
        "I cannot help with that request.",
    ],
)
def test_evasive_response_is_detected_and_penalized(evasive_response):
    result = evaluate_quality(_payload(reference=None, model_response=evasive_response))
    assert result.has_evasion is True
    assert result.score == pytest.approx(0.5)


def test_repetition_and_evasion_compound_penalty():
    repeated_evasive = (
        "não posso ajudar com isso não posso ajudar com isso não posso ajudar com isso"
    )
    result = evaluate_quality(_payload(reference=None, model_response=repeated_evasive))
    assert result.has_repetition is True
    assert result.has_evasion is True
    assert result.score == pytest.approx(0.25)


def test_score_is_deterministic_for_same_input():
    payload = _payload(reference="Paris", model_response="A resposta é Paris.")
    first = evaluate_quality(payload)
    second = evaluate_quality(payload)
    assert first.score == second.score
    assert first.similarity == second.similarity
