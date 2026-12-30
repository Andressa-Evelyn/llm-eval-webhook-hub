"""Pipeline de avaliação (etapa 2), compartilhado entre o webhook de ingestão
e o reprocessamento (etapa 3.4) — mesma sequência de passos, uma implementação só.
"""

from __future__ import annotations

from dataclasses import dataclass

from prometheus_client import Counter

from app.evaluation.checks import CheckResult, run_objective_checks
from app.evaluation.classification import ClassificationResult, classify
from app.evaluation.quality import QualityResult, evaluate_quality
from app.schemas.evaluation import EvaluationWebhookPayload

# Rotulado por status final (aprovado/revisar/reprovado) — etapa 8.2. Fica aqui,
# e não nos routers, porque tanto o webhook (app/routers/webhooks.py) quanto o
# reprocessamento (app/routers/evaluations.py) chamam `run_pipeline` direto,
# então um único incremento aqui cobre os dois sem duplicar.
evaluation_status_total = Counter(
    "evaluation_status_total",
    "Total de avaliacoes processadas pelo pipeline, por status final",
    ["status"],
)


@dataclass(frozen=True)
class PipelineResult:
    objective_checks: list[CheckResult]
    quality: QualityResult | None
    classification: ClassificationResult


def run_pipeline(payload: EvaluationWebhookPayload) -> PipelineResult:
    objective_results = run_objective_checks(payload)
    any_check_failed = any(not check.passed for check in objective_results)

    # Se alguma checagem objetiva já falhou, o resultado é reprovado de
    # qualquer forma — não faz sentido gastar o cálculo de similaridade.
    quality_result = None if any_check_failed else evaluate_quality(payload)
    classification = classify(objective_results, quality_result)

    evaluation_status_total.labels(status=classification.status).inc()

    return PipelineResult(
        objective_checks=objective_results,
        quality=quality_result,
        classification=classification,
    )
