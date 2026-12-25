"""Entrypoint agendável do bot de resumo diário (etapa 5.4).

Roda como `python -m daily_summary` (executado de dentro de `bot/`, com
`PYTHONPATH` incluindo `backend/` pra reaproveitar os schemas — mesmo ajuste
usado nos testes, ver `bot/pytest.ini`). Pensado pra ser chamado por
cron/Cloud Scheduler; o agendamento de verdade fica pra depois (talvez junto
da etapa 7). Builda o resumo do dia e envia pro Discord; qualquer falha (API
fora do ar, webhook mal configurado, erro HTTP) é logada e termina o
processo com código de saída diferente de zero, pra aparecer como falha no
agendador.
"""

from __future__ import annotations

import logging
import sys

from api_client import EvaluationApiClient
from daily_summary_builder import build_daily_summary
from discord_sender import send_daily_summary

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def run() -> None:
    with EvaluationApiClient() as client:
        summary = build_daily_summary(client)

    logger.info(
        "Resumo de %s: total=%d aprovado=%d revisar=%d reprovado=%d pendencias=%d",
        summary.day,
        summary.total,
        summary.counts_by_status.get("aprovado", 0),
        summary.counts_by_status.get("revisar", 0),
        summary.counts_by_status.get("reprovado", 0),
        len(summary.pending),
    )

    send_daily_summary(summary)
    logger.info("Resumo de %s enviado ao Discord", summary.day)


def main() -> int:
    try:
        run()
    except Exception:
        logger.exception("Falha ao gerar/enviar o resumo diário")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
