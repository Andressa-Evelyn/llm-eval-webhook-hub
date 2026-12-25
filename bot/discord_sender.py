"""Formatação e envio do resumo diário no Discord (etapa 5.3).

Monta o payload no formato que o Discord espera pra executar um webhook
(`username`/`embeds`/`fields`) e envia via `httpx.post`. Diferente do JSON
genérico de `alerts.py` (consumido por quem configurar `ALERT_WEBHOOK_URL`
na API) — aqui o destinatário é sempre o Discord, então o payload já sai no
formato dele. Doc:
https://discord.com/developers/docs/resources/webhook#execute-webhook
"""

from __future__ import annotations

import os
from typing import Any

import httpx

from daily_summary_builder import DailySummary

DISCORD_WEBHOOK_URL_ENV = "DISCORD_WEBHOOK_URL"
REQUEST_TIMEOUT_SECONDS = 10.0
MAX_PENDING_LINES = 10

_BOT_USERNAME = "LLM Eval Hub"
_COLOR_SEM_DADOS = 0x95A5A6
_COLOR_APROVADO = 0x2ECC71
_COLOR_ATENCAO = 0xF1C40F
_COLOR_CRITICO = 0xE74C3C


def _pick_color(summary: DailySummary) -> int:
    if summary.total == 0:
        return _COLOR_SEM_DADOS
    rate = summary.approval_rate
    assert rate is not None  # total > 0 garante que a taxa foi calculada
    if rate >= 0.9:
        return _COLOR_APROVADO
    if rate >= 0.5:
        return _COLOR_ATENCAO
    return _COLOR_CRITICO


def _format_approval_rate(summary: DailySummary) -> str:
    if summary.approval_rate is None:
        return "N/A"
    return f"{summary.approval_rate:.0%}"


def _format_pending_field_value(summary: DailySummary) -> str:
    lines = [
        f"`{record.id}` ({record.status}) — {record.model_name}"
        for record in summary.pending[:MAX_PENDING_LINES]
    ]
    remaining = len(summary.pending) - len(lines)
    if remaining > 0:
        lines.append(f"... e mais {remaining}")
    return "\n".join(lines)


def build_discord_payload(summary: DailySummary) -> dict[str, Any]:
    fields = [
        {"name": "Total", "value": str(summary.total), "inline": True},
        {"name": "Aprovado", "value": str(summary.counts_by_status.get("aprovado", 0)), "inline": True},
        {"name": "Revisar", "value": str(summary.counts_by_status.get("revisar", 0)), "inline": True},
        {"name": "Reprovado", "value": str(summary.counts_by_status.get("reprovado", 0)), "inline": True},
        {"name": "Taxa de aprovação", "value": _format_approval_rate(summary), "inline": True},
    ]
    if summary.pending:
        fields.append(
            {
                "name": f"Pendências ({len(summary.pending)})",
                "value": _format_pending_field_value(summary),
                "inline": False,
            }
        )

    return {
        "username": _BOT_USERNAME,
        "embeds": [
            {
                "title": f"Resumo diário — {summary.day.isoformat()}",
                "color": _pick_color(summary),
                "fields": fields,
            }
        ],
    }


def send_daily_summary(summary: DailySummary, webhook_url: str | None = None) -> None:
    """Envia o resumo pro Discord. Levanta exceção se não houver URL configurada
    ou se o envio falhar — ao contrário do alerta de falha crítica da API
    (best-effort), aqui enviar o resumo É o trabalho do script, então uma
    falha deve aparecer (5.4 decide o que fazer com isso no entrypoint)."""
    url = webhook_url or os.environ.get(DISCORD_WEBHOOK_URL_ENV)
    if not url:
        raise RuntimeError(f"{DISCORD_WEBHOOK_URL_ENV} não configurada")

    payload = build_discord_payload(summary)
    response = httpx.post(url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
