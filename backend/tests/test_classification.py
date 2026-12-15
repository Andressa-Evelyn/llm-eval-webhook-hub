import pytest

from app.evaluation.checks import CheckResult
from app.evaluation.classification import (
    QUALITY_APPROVED_THRESHOLD,
    QUALITY_REVIEW_THRESHOLD,
    classify,
)
from app.evaluation.quality import QualityResult

ALL_CHECKS_PASS = [
    CheckResult(name="not_empty", passed=True, reason="ok"),
    CheckResult(name="size_limit", passed=True, reason="ok"),
    CheckResult(name="latency_sla", passed=True, reason="ok"),
    CheckResult(name="expected_format", passed=True, reason="ok"),
    CheckResult(name="forbidden_patterns", passed=True, reason="ok"),
]


def _quality(score: float) -> QualityResult:
    return QualityResult(
        score=score,
        similarity=score,
        has_repetition=False,
        has_evasion=False,
        reason="teste",
    )


def test_high_score_with_passing_checks_is_aprovado():
    result = classify(ALL_CHECKS_PASS, _quality(QUALITY_APPROVED_THRESHOLD))
    assert result.status == "aprovado"


def test_mid_score_with_passing_checks_is_revisar():
    midpoint = (QUALITY_APPROVED_THRESHOLD + QUALITY_REVIEW_THRESHOLD) / 2
    result = classify(ALL_CHECKS_PASS, _quality(midpoint))
    assert result.status == "revisar"


def test_score_at_review_threshold_is_revisar():
    result = classify(ALL_CHECKS_PASS, _quality(QUALITY_REVIEW_THRESHOLD))
    assert result.status == "revisar"


def test_low_score_with_passing_checks_is_reprovado():
    result = classify(ALL_CHECKS_PASS, _quality(QUALITY_REVIEW_THRESHOLD - 0.01))
    assert result.status == "reprovado"


def test_any_failed_check_is_reprovado_even_with_perfect_score():
    checks = ALL_CHECKS_PASS[:-1] + [
        CheckResult(name="forbidden_patterns", passed=False, reason="padrão proibido")
    ]
    result = classify(checks, _quality(1.0))
    assert result.status == "reprovado"
    assert "forbidden_patterns" in result.reason


def test_multiple_failed_checks_are_all_named_in_reason():
    checks = [
        CheckResult(name="not_empty", passed=False, reason="vazio"),
        CheckResult(name="latency_sla", passed=False, reason="lento"),
    ] + ALL_CHECKS_PASS[2:]
    result = classify(checks, _quality(1.0))
    assert result.status == "reprovado"
    assert "not_empty" in result.reason
    assert "latency_sla" in result.reason


def test_failed_check_is_reprovado_even_without_quality_result():
    # Uso real do endpoint: se uma checagem já falhou, evaluate_quality nem é
    # chamado, então quality chega como None.
    checks = ALL_CHECKS_PASS[:-1] + [
        CheckResult(name="forbidden_patterns", passed=False, reason="padrão proibido")
    ]
    result = classify(checks, None)
    assert result.status == "reprovado"
    assert "forbidden_patterns" in result.reason


def test_missing_quality_with_all_checks_passing_raises():
    with pytest.raises(ValueError):
        classify(ALL_CHECKS_PASS, None)
