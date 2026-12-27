"""Lista de avaliações do dashboard (etapa 6.3).

Tabela paginada consumindo GET /evaluations, com os mesmos filtros de status
e intervalo de datas da API (etapa 3). O número da página atual fica em
`st.session_state` pra sobreviver aos reruns do Streamlit a cada interação;
trocar um filtro volta pra página 1, pra não ficar preso numa página vazia.
"""

from __future__ import annotations

import streamlit as st
from api_client import EvaluationApiClient
from evaluations_table import build_rows, fetch_page

st.set_page_config(page_title="Lista de avaliações", page_icon="📋", layout="wide")
st.title("Lista de avaliações")

if "evaluations_page" not in st.session_state:
    st.session_state.evaluations_page = 1

with st.sidebar:
    st.header("Filtros")
    status_label = st.selectbox("Status", ["Todos", "aprovado", "revisar", "reprovado"])
    status = None if status_label == "Todos" else status_label
    received_from = st.date_input("Data inicial", value=None)
    received_to = st.date_input("Data final", value=None)

current_filters = (status, received_from, received_to)
if st.session_state.get("evaluations_filters") != current_filters:
    st.session_state.evaluations_page = 1
    st.session_state.evaluations_filters = current_filters

client = EvaluationApiClient()
page = fetch_page(
    client,
    page=st.session_state.evaluations_page,
    status=status,
    received_from=received_from,
    received_to=received_to,
)

st.caption(f"Página {page.page} de {page.total_pages} — {page.total} avaliação(ões)")
st.dataframe(build_rows(page.items), width="stretch", hide_index=True)

col_prev, col_next = st.columns(2)
if col_prev.button("◀ Anterior", disabled=page.page <= 1):
    st.session_state.evaluations_page -= 1
    st.rerun()
if col_next.button("Próxima ▶", disabled=page.page >= page.total_pages):
    st.session_state.evaluations_page += 1
    st.rerun()
