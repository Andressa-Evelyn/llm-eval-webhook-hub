"""Lista de avaliações do dashboard (etapa 6.3).

Tabela paginada consumindo GET /evaluations, com os mesmos filtros de status
e intervalo de datas da API (etapa 3). O número da página atual fica em
`st.session_state` pra sobreviver aos reruns do Streamlit a cada interação;
trocar um filtro volta pra página 1, pra não ficar preso numa página vazia.

Seleção de linha (etapa 6.4): `st.dataframe` com `selection_mode="single-row"`
deixa escolher uma avaliação; o botão leva pra página de detalhe passando o
`id` via query param, em vez de `st.session_state` (assim a URL do detalhe
pode ser compartilhada/recarregada diretamente).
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
selection = st.dataframe(
    build_rows(page.items),
    width="stretch",
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
)
selected_rows = selection.selection.rows if selection else []
selected_id = page.items[selected_rows[0]].id if selected_rows else None

if st.button("Ver detalhes da selecionada", disabled=selected_id is None):
    st.switch_page("pages/2_Detalhe_da_Avaliacao.py", query_params={"id": selected_id})

col_prev, col_next = st.columns(2)
if col_prev.button("◀ Anterior", disabled=page.page <= 1):
    st.session_state.evaluations_page -= 1
    st.rerun()
if col_next.button("Próxima ▶", disabled=page.page >= page.total_pages):
    st.session_state.evaluations_page += 1
    st.rerun()
