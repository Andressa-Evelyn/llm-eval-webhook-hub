"""Detalhe de uma avaliação e reprocessamento manual (etapa 6.4).

Chegada aqui via seleção de uma linha na lista (etapa 6.3), que navega pra cá
com `st.switch_page(..., query_params={"id": ...})`. Sem um `id` na URL (acesso
direto à página), mostra uma mensagem e um link de volta pra lista.
"""

from __future__ import annotations

import httpx
import streamlit as st
from api_client import EvaluationApiClient
from evaluation_detail import load_detail, reprocess

st.set_page_config(page_title="Detalhe da avaliação", page_icon="🔍", layout="wide")
st.title("Detalhe da avaliação")

evaluation_id = st.query_params.get("id")
if not evaluation_id:
    st.info("Selecione uma avaliação na lista para ver o detalhe.")
    st.page_link("pages/1_Lista_de_Avaliacoes.py", label="← Voltar à lista")
    st.stop()

st.page_link("pages/1_Lista_de_Avaliacoes.py", label="← Voltar à lista")

if st.session_state.pop("just_reprocessed", False):
    st.success("Avaliação reprocessada.")

client = EvaluationApiClient()
try:
    detail = load_detail(client, evaluation_id)
except httpx.HTTPStatusError:
    st.error(f"Avaliação '{evaluation_id}' não encontrada.")
    st.stop()

record = detail.record

col_status, col_score, col_latency = st.columns(3)
col_status.metric("Status", record.status)
col_score.metric("Quality score", f"{record.quality_score:.2f}" if record.quality_score is not None else "N/A")
col_latency.metric("Latência (ms)", record.latency_ms)

st.caption(f"id: {record.id} · modelo: {record.model_name} · recebido em: {record.received_at.isoformat()}")

st.subheader("Prompt")
st.text(record.prompt)

if record.reference:
    st.subheader("Referência")
    st.text(record.reference)

st.subheader("Resposta do modelo")
st.text(record.model_response)

st.subheader("Motivo da classificação")
st.text(record.classification_reason)

st.subheader("Checagens objetivas")
st.dataframe(detail.objective_checks_rows, width="stretch", hide_index=True)

st.divider()
if st.button("Reprocessar"):
    try:
        reprocess(client, evaluation_id)
    except httpx.HTTPStatusError:
        st.error("Falha ao reprocessar — a avaliação pode ter sido removida.")
    else:
        st.session_state["just_reprocessed"] = True
        st.rerun()
