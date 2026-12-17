from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class EvaluationWebhookPayload(BaseModel):
    """Formato esperado no corpo de POST /webhooks/llm-evaluations."""

    prompt: str = Field(..., min_length=1, description="Pergunta ou instrução enviada ao modelo")
    reference: str | None = Field(
        default=None, description="Resposta de referência/gabarito, quando houver"
    )
    model_response: str = Field(..., min_length=1, description="Resposta gerada pelo modelo")
    model_name: str = Field(..., min_length=1, description="Identificador do modelo que gerou a resposta")
    latency_ms: int = Field(..., ge=0, description="Latência da chamada ao modelo, em milissegundos")
    expected_format: Literal["text", "json"] = Field(
        default="text", description="Formato esperado da resposta, usado nas checagens objetivas"
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Metadados adicionais livres")


class EvaluationCheckDetail(BaseModel):
    """Resultado de uma checagem objetiva, exposto na resposta da API."""

    name: str
    passed: bool
    reason: str


class EvaluationRecord(EvaluationWebhookPayload):
    """Payload recebido, já com identificador, horário e resultado da avaliação."""

    id: str
    received_at: datetime
    idempotency_key: str
    status: Literal["aprovado", "revisar", "reprovado"]
    quality_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Nulo quando alguma checagem objetiva falhou e a avaliação de qualidade foi pulada",
    )
    objective_checks: list[EvaluationCheckDetail]
    classification_reason: str


class EvaluationListResponse(BaseModel):
    """Resposta paginada de GET /evaluations."""

    items: list[EvaluationRecord]
    total: int
    limit: int
    offset: int
