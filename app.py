from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from src.estudos_mcp.agent import ask_analysis_agent
from src.estudos_mcp.mcp_client import call_mcp_tool
from src.estudos_mcp.models import ChatMessage, DataSourceProfile


st.set_page_config(page_title="Estudos MCP", layout="wide")

st.title("MVP de leitura para analise multiagente")
st.write(
    "Envie uma base em CSV, Excel ou SQLite para gerar preview, schema e sinais que serao usados pelo agente antes do ELT."
)


if "chat_history" not in st.session_state:
    st.session_state.chat_history = []


def persist_uploaded_file(uploaded_source) -> str:
    suffix = Path(uploaded_source.name).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(uploaded_source.getbuffer())
        return temp_file.name


def render_profile(profile_data) -> None:
    st.subheader("Resumo da fonte")
    col1, col2, col3 = st.columns(3)
    col1.metric("Formato", profile_data.source_type)
    col2.metric("Entidade selecionada", profile_data.selected_entity or "pendente")
    col3.metric("Entidades disponiveis", len(profile_data.available_entities))

    if profile_data.requires_user_selection:
        st.info(profile_data.selection_label)
        return

    table = profile_data.tables[0]

    st.subheader("Preview")
    st.dataframe(pd.DataFrame(table.preview), use_container_width=True)

    st.subheader("Colunas")
    column_rows = [
        {
            "name": column.name,
            "dtype": column.dtype,
            "semantic_role": column.semantic_role,
            "null_count": column.null_count,
            "null_ratio": round(column.null_ratio, 4),
            "unique_count": column.unique_count,
            "sample_values": ", ".join(column.sample_values),
            "stats": json.dumps(column.stats, ensure_ascii=True),
        }
        for column in table.columns
    ]
    st.dataframe(pd.DataFrame(column_rows), use_container_width=True)

    with st.expander("Contrato padronizado"):
        st.json(profile_data.model_dump())


def render_chat(profile_data) -> None:
    st.subheader("Interacao com o agente")
    st.caption("Os prompts do agente estao em arquivos .md dentro da pasta prompts.")

    for message in st.session_state.chat_history:
        with st.chat_message(message.role):
            st.markdown(message.content)

    user_prompt = st.chat_input("Pergunte ao agente o que voce quer investigar nessa base")

    if user_prompt:
        user_message = ChatMessage(role="user", content=user_prompt)
        st.session_state.chat_history.append(user_message)

        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Consultando o agente..."):
                try:
                    answer = ask_analysis_agent(
                        user_question=user_prompt,
                        profile=profile_data,
                        history=st.session_state.chat_history[:-1],
                    )
                except (requests.RequestException, ValueError) as exc:
                    answer = (
                        "Nao foi possivel consultar o agente agora. "
                        "Verifique se GROQ_API_KEY esta definida no ambiente e se a chamada para a API esta valida. "
                        f"Detalhe tecnico: {exc}"
                    )

            st.markdown(answer)
            st.session_state.chat_history.append(ChatMessage(role="assistant", content=answer))


uploaded_source_file = st.file_uploader(
    "Selecione a base para analise",
    type=["csv", "xlsx", "xls", "sqlite", "db"],
)

if uploaded_source_file is not None:
    temp_path = persist_uploaded_file(uploaded_source_file)
    initial_profile = DataSourceProfile.model_validate(
        call_mcp_tool("inspect_data_source", {"file_path": temp_path})
    )

    if initial_profile.requires_user_selection:
        entity_name = st.selectbox(
            initial_profile.selection_label,
            options=initial_profile.available_entities,
            index=None,
            placeholder="Selecione uma opcao",
        )
        if entity_name:
            selected_profile = DataSourceProfile.model_validate(
                call_mcp_tool(
                    "inspect_data_source",
                    {"file_path": temp_path, "entity_name": entity_name},
                )
            )
            render_profile(selected_profile)
            render_chat(selected_profile)
    else:
        render_profile(initial_profile)
        render_chat(initial_profile)