"""Consolidação do resumo diário (etapa 5.2).

Busca as avaliações recebidas em um dia (paginando pela API interna), agrega
por status, calcula a taxa de aprovação e separa as pendências (`reprovado`/
`revisar`) pra destacar no resumo. Só leitura — não aciona reprocessamento
(decisão confirmada: isso continua uma ação manual via API/dashboard).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from api_client import EvaluationApiClient
from app.schemas.evaluation import EvaluationRecord

PAGE_SIZE = 200


@dataclass
class DailySummary:
    day: date
    total: int
    counts_by_status: dict[str, int]
    pending: list[EvaluationRecord] = field(default_factory=list)

    @property
    def approval_rate(self) -> float | None:
        """None quando não houve avaliações no dia (taxa não se aplica)."""
        if self.total == 0:
            return None
        return self.counts_by_status.get("aprovado", 0) / self.total


def _fetch_all_for_day(client: EvaluationApiClient, day: date) -> list[EvaluationRecord]:
    records: list[EvaluationRecord] = []
    offset = 0
    while True:
        page = client.list_evaluations(received_from=day, received_to=day, limit=PAGE_SIZE, offset=offset)
        records.extend(page.items)
        offset += len(page.items)
        if not page.items or offset >= page.total:
            break
    return records


def build_daily_summary(client: EvaluationApiClient, day: date | None = None) -> DailySummary:
    target_day = day if day is not None else datetime.now(timezone.utc).date()
    records = _fetch_all_for_day(client, target_day)

    counts_by_status = {"aprovado": 0, "revisar": 0, "reprovado": 0}
    pending: list[EvaluationRecord] = []
    for record in records:
        counts_by_status[record.status] = counts_by_status.get(record.status, 0) + 1
        if record.status in ("reprovado", "revisar"):
            pending.append(record)

    return DailySummary(
        day=target_day,
        total=len(records),
        counts_by_status=counts_by_status,
        pending=pending,
    )
