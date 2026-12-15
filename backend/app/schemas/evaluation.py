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


class EvaluationRecord(EvaluationWebhookPayload):
    """Payload recebido, já com o identificador e o horário de recebimento atribuídos pela API."""

    id: str
    received_at: datetime
    idempotency_key: str
