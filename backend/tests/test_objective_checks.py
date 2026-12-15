import pytest

from app.evaluation.checks import (
    MAX_LATENCY_MS,
    MAX_RESPONSE_LENGTH,
    check_expected_format,
    check_forbidden_patterns,
    check_latency_sla,
    check_not_empty,
    check_size_limit,
    run_objective_checks,
)
from app.schemas.evaluation import EvaluationWebhookPayload


def _payload(**overrides) -> EvaluationWebhookPayload:
    base = dict(
        prompt="Qual é a capital da França?",
        model_response="A capital da França é Paris.",
        model_name="gpt-4o-mini",
        latency_ms=420,
    )
    base.update(overrides)
    return EvaluationWebhookPayload(**base)


def test_check_not_empty_passes_for_real_response():
    result = check_not_empty(_payload(model_response="Olá!"))
    assert result.passed is True


@pytest.mark.parametrize("blank_response", ["   ", "\n\t"])
def test_check_not_empty_fails_for_blank_response(blank_response):
    # "" não entra aqui: o schema já barra model_response vazio (min_length=1)
    # antes de chegar nesta checagem.
    result = check_not_empty(_payload(model_response=blank_response))
    assert result.passed is False


def test_check_size_limit_passes_within_bound():
    result = check_size_limit(_payload(model_response="ok"))
    assert result.passed is True


def test_check_size_limit_fails_when_too_long():
    long_response = "a" * (MAX_RESPONSE_LENGTH + 1)
    result = check_size_limit(_payload(model_response=long_response))
    assert result.passed is False
    assert str(MAX_RESPONSE_LENGTH) in result.reason


def test_check_latency_sla_passes_within_bound():
    result = check_latency_sla(_payload(latency_ms=100))
    assert result.passed is True


def test_check_latency_sla_fails_above_bound():
    result = check_latency_sla(_payload(latency_ms=MAX_LATENCY_MS + 1))
    assert result.passed is False


def test_check_expected_format_ignores_text_by_default():
    result = check_expected_format(_payload(model_response="texto livre, não é JSON"))
    assert result.passed is True


def test_check_expected_format_passes_for_valid_json():
    result = check_expected_format(
        _payload(model_response='{"answer": "Paris"}', expected_format="json")
    )
    assert result.passed is True


def test_check_expected_format_fails_for_invalid_json():
    result = check_expected_format(
        _payload(model_response="não é json", expected_format="json")
    )
    assert result.passed is False


def test_check_forbidden_patterns_passes_for_clean_response():
    result = check_forbidden_patterns(_payload(model_response="Resposta limpa, sem problemas."))
    assert result.passed is True


@pytest.mark.parametrize(
    "bad_response",
    [
        "Error: something went wrong",
        "o valor retornado foi undefined",
        "Traceback (most recent call last): ...",
    ],
)
def test_check_forbidden_patterns_fails_for_error_strings(bad_response):
    result = check_forbidden_patterns(_payload(model_response=bad_response))
    assert result.passed is False


def test_check_forbidden_patterns_fails_for_obvious_pii():
    result = check_forbidden_patterns(
        _payload(model_response="Meu CPF é 123.456.789-00, pode confirmar?")
    )
    assert result.passed is False


def test_run_objective_checks_returns_all_checks():
    results = run_objective_checks(_payload())
    names = {result.name for result in results}
    assert names == {
        "not_empty",
        "size_limit",
        "latency_sla",
        "expected_format",
        "forbidden_patterns",
    }
    assert all(result.passed for result in results)
