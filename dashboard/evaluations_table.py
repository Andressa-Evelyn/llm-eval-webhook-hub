"""Paginação e formatação da lista de avaliações do dashboard (etapa 6.3).

`fetch_page` traduz um número de página (1-indexado, como faz sentido numa
UI) pros parâmetros `limit`/`offset` que a API já usa (etapa 3), e `build_rows`
formata os registros pra exibição em tabela sem mexer no schema original.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from api_client import EvaluationApiClient
from app.schemas.evaluation import EvaluationRecord

DEFAULT_PAGE_SIZE = 20
PROMPT_PREVIEW_LENGTH = 80


@dataclass
class EvaluationsPage:
    items: list[EvaluationRecord]
    total: int
    page: int
    page_size: int

    @property
    def total_pages(self) -> int:
        """Sempre pelo menos 1, mesmo sem resultados — evita "página 1 de 0"."""
        if self.total == 0:
            return 1
        return -(-self.total // self.page_size)


def fetch_page(
    client: EvaluationApiClient,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    status: Literal["aprovado", "revisar", "reprovado"] | None = None,
    received_from: date | None = None,
    received_to: date | None = None,
) -> EvaluationsPage:
    offset = (page - 1) * page_size
    response = client.list_evaluations(
        status=status,
        received_from=received_from,
        received_to=received_to,
        limit=page_size,
        offset=offset,
    )
    return EvaluationsPage(items=response.items, total=response.total, page=page, page_size=page_size)


def _truncate(text: str, length: int) -> str:
    if len(text) <= length:
        return text
    return text[: length - 1] + "…"


def build_rows(items: list[EvaluationRecord]) -> list[dict]:
    return [
        {
            "id": record.id,
            "recebido_em": record.received_at.isoformat(),
            "modelo": record.model_name,
            "status": record.status,
            "quality_score": record.quality_score,
            "latency_ms": record.latency_ms,
            "prompt": _truncate(record.prompt, PROMPT_PREVIEW_LENGTH),
        }
        for record in items
    ]
