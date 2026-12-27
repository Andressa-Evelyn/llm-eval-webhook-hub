"""Dashboard de avaliações — página de indicadores (etapa 6.2).

Mostra os indicadores agregados (total, contagem por status e taxa de
aprovação) do período selecionado na sidebar. Lê a API interna via
`EvaluationApiClient` (etapa 6.1); a URL da API é configurável pela env
`API_BASE_URL` (default http://localhost:8080).
"""

from __future__ import annotations

import streamlit as st
from api_client import EvaluationApiClient
from indicators import build_indicators

st.set_page_config(page_title="LLM Eval Dashboard", page_icon="📊", layout="wide")
st.title("Indicadores")

with st.sidebar:
    st.header("Período")
    received_from = st.date_input("Data inicial", value=None)
    received_to = st.date_input("Data final", value=None)

client = EvaluationApiClient()
indicators = build_indicators(client, received_from=received_from, received_to=received_to)

col_total, col_aprovado, col_revisar, col_reprovado, col_taxa = st.columns(5)
col_total.metric("Total", indicators.total)
col_aprovado.metric("Aprovado", indicators.counts_by_status["aprovado"])
col_revisar.metric("Revisar", indicators.counts_by_status["revisar"])
col_reprovado.metric("Reprovado", indicators.counts_by_status["reprovado"])
col_taxa.metric(
    "Taxa de aprovação",
    f"{indicators.approval_rate:.0%}" if indicators.approval_rate is not None else "N/A",
)
