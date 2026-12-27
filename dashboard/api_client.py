"""Cliente HTTP da API interna para o dashboard (etapa 6.1).

Encapsula as chamadas à API REST do backend (etapa 3), reaproveitando os
schemas Pydantic já existentes em `app.schemas.evaluation` em vez de duplicar
validação — mesmo padrão do `bot/api_client.py` (etapa 5.1), mas com os três
endpoints que o dashboard precisa: listagem, detalhe e reprocessamento manual.
O dashboard roda como processo separado do servidor FastAPI; o caminho do
backend precisa estar em PYTHONPATH (ver dashboard/pytest.ini para os testes).
"""

from __future__ import annotations

import os
from datetime import date
from typing import Literal

import httpx
from app.schemas.evaluation import EvaluationListResponse, EvaluationRecord

API_BASE_URL_ENV = "API_BASE_URL"
DEFAULT_API_BASE_URL = "http://localhost:8080"
REQUEST_TIMEOUT_SECONDS = 10.0


class EvaluationApiClient:
    """Cliente HTTP para os endpoints de consulta e reprocessamento do backend."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        resolved_base_url = base_url or os.environ.get(API_BASE_URL_ENV, DEFAULT_API_BASE_URL)
        self._client = httpx.Client(base_url=resolved_base_url, timeout=timeout, transport=transport)

    @property
    def base_url(self) -> str:
        return str(self._client.base_url)

    def list_evaluations(
        self,
        status: Literal["aprovado", "revisar", "reprovado"] | None = None,
        received_from: date | None = None,
        received_to: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> EvaluationListResponse:
        params: dict[str, str | int] = {"limit": limit, "offset": offset}
        if status is not None:
            params["status"] = status
        if received_from is not None:
            params["received_from"] = received_from.isoformat()
        if received_to is not None:
            params["received_to"] = received_to.isoformat()

        response = self._client.get("/evaluations", params=params)
        response.raise_for_status()
        return EvaluationListResponse.model_validate(response.json())

    def get_evaluation(self, id: str) -> EvaluationRecord:
        response = self._client.get(f"/evaluations/{id}")
        response.raise_for_status()
        return EvaluationRecord.model_validate(response.json())

    def reprocess_evaluation(self, id: str) -> EvaluationRecord:
        response = self._client.post(f"/evaluations/{id}/reprocess")
        response.raise_for_status()
        return EvaluationRecord.model_validate(response.json())

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> EvaluationApiClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
