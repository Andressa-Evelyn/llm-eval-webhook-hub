"""Alerta em falha crítica (etapa 2.5).

Quando uma avaliação é classificada como `reprovado`, dispara um POST para
uma URL de alerta configurável (pensado pra integrar com um webhook do
Discord). Alertar é best-effort: se a variável de ambiente não estiver
configurada, ou o POST falhar, a avaliação já foi salva e respondida
normalmente — uma falha aqui nunca pode quebrar o fluxo principal do webhook.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

from app.schemas.evaluation import EvaluationRecord

logger = logging.getLogger(__name__)

ALERT_WEBHOOK_URL_ENV = "ALERT_WEBHOOK_URL"
ALERT_TIMEOUT_SECONDS = 5.0


def _build_alert_payload(record: EvaluationRecord) -> dict[str, Any]:
    failed_checks = [check.name for check in record.objective_checks if not check.passed]
    return {
        "evaluation_id": record.id,
        "model_name": record.model_name,
        "status": record.status,
        "quality_score": record.quality_score,
        "classification_reason": record.classification_reason,
        "failed_checks": failed_checks,
    }


def send_critical_alert(record: EvaluationRecord) -> None:
    """Dispara o alerta para `ALERT_WEBHOOK_URL`, se configurada, quando reprovado."""
    if record.status != "reprovado":
        return

    url = os.environ.get(ALERT_WEBHOOK_URL_ENV)
    if not url:
        return

    payload = _build_alert_payload(record)
    try:
        httpx.post(url, json=payload, timeout=ALERT_TIMEOUT_SECONDS)
    except httpx.HTTPError:
        logger.warning(
            "Falha ao enviar alerta de avaliação reprovada (id=%s) para %s",
            record.id,
            url,
            exc_info=True,
        )
