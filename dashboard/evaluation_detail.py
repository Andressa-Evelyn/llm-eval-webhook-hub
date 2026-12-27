"""Detalhe de uma avaliação e reprocessamento manual (etapa 6.4).

`load_detail` busca o registro completo em GET /evaluations/{id} e
`reprocess` aciona POST /evaluations/{id}/reprocess (etapa 3) — o dashboard
não reimplementa o pipeline de avaliação, só chama a API que já faz isso
(decisão confirmada na etapa 5.2: reprocessar continua uma ação manual via
API/dashboard, não automática). `objective_checks_rows` formata as checagens
objetivas pra exibição em tabela, no mesmo espírito do `build_rows` da 6.3.
"""

from __future__ import annotations

from dataclasses import dataclass

from api_client import EvaluationApiClient
from app.schemas.evaluation import EvaluationRecord


@dataclass
class EvaluationDetail:
    record: EvaluationRecord

    @property
    def objective_checks_rows(self) -> list[dict]:
        return [
            {"checagem": check.name, "passou": check.passed, "motivo": check.reason}
            for check in self.record.objective_checks
        ]


def load_detail(client: EvaluationApiClient, id: str) -> EvaluationDetail:
    return EvaluationDetail(record=client.get_evaluation(id))


def reprocess(client: EvaluationApiClient, id: str) -> EvaluationDetail:
    return EvaluationDetail(record=client.reprocess_evaluation(id))
