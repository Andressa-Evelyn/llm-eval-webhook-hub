"""Classificação final da avaliação (etapa 2.3).

Combina as checagens objetivas (regras "duras" — qualquer falha já é
suficiente pra reprovar, independente do score de qualidade) com o score de
qualidade (heurística "macia" — decide entre aprovado/revisar/reprovado por
faixas de score, pros casos em que as checagens objetivas passam mas o
conteúdo ainda pode estar ruim).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.evaluation.checks import CheckResult
from app.evaluation.quality import QualityResult

EvaluationStatus = Literal["aprovado", "revisar", "reprovado"]

# Thresholds configuráveis: quality_score >= APPROVED → aprovado;
# entre REVIEW e APPROVED → revisar; abaixo de REVIEW → reprovado.
QUALITY_APPROVED_THRESHOLD = 0.8
QUALITY_REVIEW_THRESHOLD = 0.5


@dataclass(frozen=True)
class ClassificationResult:
    status: EvaluationStatus
    reason: str


def classify(
    objective_checks: list[CheckResult],
    quality: QualityResult | None,
) -> ClassificationResult:
    """Combina checagens objetivas com o score de qualidade.

    Quando alguma checagem objetiva falha, a avaliação de qualidade nem
    precisa ter sido calculada — `quality` pode vir `None` (é o que o
    endpoint do webhook faz: só chama `evaluate_quality` depois de saber que
    todas as checagens passaram, pra não gastar o cálculo à toa).
    """
    failed_checks = [check for check in objective_checks if not check.passed]
    if failed_checks:
        failed_names = ", ".join(check.name for check in failed_checks)
        return ClassificationResult(
            status="reprovado",
            reason=f"checagem(ns) objetiva(s) falharam: {failed_names}",
        )

    if quality is None:
        raise ValueError("quality é obrigatório quando todas as checagens objetivas passam")

    if quality.score >= QUALITY_APPROVED_THRESHOLD:
        return ClassificationResult(
            status="aprovado",
            reason=(
                f"checagens objetivas ok; quality_score {quality.score:.2f} "
                f">= {QUALITY_APPROVED_THRESHOLD}"
            ),
        )
    if quality.score >= QUALITY_REVIEW_THRESHOLD:
        return ClassificationResult(
            status="revisar",
            reason=(
                f"checagens objetivas ok; quality_score {quality.score:.2f} "
                f"entre {QUALITY_REVIEW_THRESHOLD} e {QUALITY_APPROVED_THRESHOLD}"
            ),
        )
    return ClassificationResult(
        status="reprovado",
        reason=(
            f"checagens objetivas ok; quality_score {quality.score:.2f} "
            f"< {QUALITY_REVIEW_THRESHOLD}"
        ),
    )
