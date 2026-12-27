"""Agregação de indicadores do dashboard (etapa 6.2).

Busca as avaliações no período selecionado (paginando pela API interna) e
agrega por status, calculando total e taxa de aprovação — mesma lógica de
agregação do bot (etapa 5.2), mas aqui o período é livre: `received_from`/
`received_to` opcionais (quando ambos ausentes, cobre todo o histórico),
porque a consulta no dashboard é interativa, não fixa em "hoje".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from api_client import EvaluationApiClient
from app.schemas.evaluation import EvaluationRecord

PAGE_SIZE = 200


@dataclass
class Indicators:
    total: int
    counts_by_status: dict[str, int]

    @property
    def approval_rate(self) -> float | None:
        """None quando não há avaliações no período (taxa não se aplica)."""
        if self.total == 0:
            return None
        return self.counts_by_status.get("aprovado", 0) / self.total


def _fetch_all(
    client: EvaluationApiClient,
    received_from: date | None,
    received_to: date | None,
) -> list[EvaluationRecord]:
    records: list[EvaluationRecord] = []
    offset = 0
    while True:
        page = client.list_evaluations(
            received_from=received_from,
            received_to=received_to,
            limit=PAGE_SIZE,
            offset=offset,
        )
        records.extend(page.items)
        offset += len(page.items)
        if not page.items or offset >= page.total:
            break
    return records


def build_indicators(
    client: EvaluationApiClient,
    received_from: date | None = None,
    received_to: date | None = None,
) -> Indicators:
    records = _fetch_all(client, received_from, received_to)

    counts_by_status = {"aprovado": 0, "revisar": 0, "reprovado": 0}
    for record in records:
        counts_by_status[record.status] = counts_by_status.get(record.status, 0) + 1

    return Indicators(total=len(records), counts_by_status=counts_by_status)
