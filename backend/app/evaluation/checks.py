"""Checagens objetivas sobre a resposta do modelo (etapa 2.1).

Regras determinísticas e baratas de calcular — nenhuma delas julga a
qualidade do conteúdo da resposta, só propriedades mensuráveis dela
(vazio, tamanho, latência, formato, padrões proibidos). A avaliação de
qualidade (similaridade com a referência) fica na etapa 2.2.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.schemas.evaluation import EvaluationWebhookPayload

MAX_RESPONSE_LENGTH = 4000
MAX_LATENCY_MS = 10_000

FORBIDDEN_PATTERNS = [
    re.compile(r"\bundefined\b", re.IGNORECASE),
    re.compile(r"\berror:", re.IGNORECASE),
    re.compile(r"\bnullptr\b", re.IGNORECASE),
    re.compile(r"traceback \(most recent call last\)", re.IGNORECASE),
]

# Heurísticas simples de PII óbvio — não substituem uma checagem robusta,
# servem só para pegar os casos mais flagrantes.
PII_PATTERNS = [
    re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"),  # CPF formatado
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),  # e-mail
]


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    reason: str


def check_not_empty(payload: EvaluationWebhookPayload) -> CheckResult:
    passed = payload.model_response.strip() != ""
    reason = "Resposta vazia ou só com espaços em branco" if not passed else "Resposta não vazia"
    return CheckResult(name="not_empty", passed=passed, reason=reason)


def check_size_limit(payload: EvaluationWebhookPayload) -> CheckResult:
    length = len(payload.model_response)
    passed = length <= MAX_RESPONSE_LENGTH
    reason = (
        f"Resposta com {length} caracteres, acima do limite de {MAX_RESPONSE_LENGTH}"
        if not passed
        else f"Tamanho dentro do limite ({length} caracteres)"
    )
    return CheckResult(name="size_limit", passed=passed, reason=reason)


def check_latency_sla(payload: EvaluationWebhookPayload) -> CheckResult:
    passed = payload.latency_ms <= MAX_LATENCY_MS
    reason = (
        f"Latência de {payload.latency_ms}ms acima do SLA de {MAX_LATENCY_MS}ms"
        if not passed
        else f"Latência dentro do SLA ({payload.latency_ms}ms)"
    )
    return CheckResult(name="latency_sla", passed=passed, reason=reason)


def check_expected_format(payload: EvaluationWebhookPayload) -> CheckResult:
    if payload.expected_format != "json":
        return CheckResult(name="expected_format", passed=True, reason="Formato livre (texto), nada a validar")

    try:
        json.loads(payload.model_response)
    except json.JSONDecodeError as exc:
        return CheckResult(
            name="expected_format",
            passed=False,
            reason=f"Esperava JSON válido, mas o parse falhou: {exc}",
        )
    return CheckResult(name="expected_format", passed=True, reason="JSON válido")


def check_forbidden_patterns(payload: EvaluationWebhookPayload) -> CheckResult:
    for pattern in FORBIDDEN_PATTERNS:
        if pattern.search(payload.model_response):
            return CheckResult(
                name="forbidden_patterns",
                passed=False,
                reason=f"Padrão proibido encontrado na resposta: '{pattern.pattern}'",
            )
    for pattern in PII_PATTERNS:
        if pattern.search(payload.model_response):
            return CheckResult(
                name="forbidden_patterns",
                passed=False,
                reason="Possível PII (CPF ou e-mail) encontrado na resposta",
            )
    return CheckResult(name="forbidden_patterns", passed=True, reason="Nenhum padrão proibido encontrado")


OBJECTIVE_CHECKS = (
    check_not_empty,
    check_size_limit,
    check_latency_sla,
    check_expected_format,
    check_forbidden_patterns,
)


def run_objective_checks(payload: EvaluationWebhookPayload) -> list[CheckResult]:
    """Roda todas as checagens objetivas e devolve o resultado de cada uma."""
    return [check(payload) for check in OBJECTIVE_CHECKS]
