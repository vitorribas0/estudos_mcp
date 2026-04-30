from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from src.estudos_mcp.graph import agent_graph
from src.estudos_mcp.mcp_client import call_mcp_tool
from src.estudos_mcp.models import ChatMessage, DataSourceProfile


st.set_page_config(page_title="Estudos MCP", layout="wide")

st.title("MVP de leitura para analise multiagente")
st.write(
    "Envie uma base em CSV, Excel ou SQLite para gerar preview, schema e sinais que serao usados pelo agente antes do ELT."
)


if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "mcp_history" not in st.session_state:
    st.session_state.mcp_history = []

if "current_upload_key" not in st.session_state:
    st.session_state.current_upload_key = None

if "initial_profile_payload" not in st.session_state:
    st.session_state.initial_profile_payload = None

if "selected_profile_payloads" not in st.session_state:
    st.session_state.selected_profile_payloads = {}

if "latest_analysis_result" not in st.session_state:
    st.session_state.latest_analysis_result = None


def build_upload_key(uploaded_file_obj) -> str:
    return f"{uploaded_file_obj.name}:{uploaded_file_obj.size}"


def reset_upload_session(upload_identifier: str) -> None:
    st.session_state.current_upload_key = upload_identifier
    st.session_state.chat_history = []
    st.session_state.mcp_history = []
    st.session_state.initial_profile_payload = None
    st.session_state.selected_profile_payloads = {}
    st.session_state.latest_analysis_result = None


def persist_uploaded_file(uploaded_source) -> str:
    suffix = Path(uploaded_source.name).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(uploaded_source.getbuffer())
        return temp_file.name


def build_mcp_summary(tool_name: str, result: dict) -> str:
    if tool_name == "run_grouped_analysis_tool":
        status = result.get("status")
        if status == "executed":
            summary = result.get("summary", {})
            return (
                f"Agrupamento executado com sucesso | Linhas de entrada: {summary.get('input_row_count')} | "
                f"Linhas agregadas: {summary.get('output_row_count')} | Outliers: {summary.get('outlier_count')}"
            )
        return f"Execucao analitica nao concluida: {result.get('reason', 'sem detalhe adicional')}"

    if tool_name != "inspect_data_source":
        return "Execucao MCP concluida."

    tables = result.get("tables", [])
    if tables:
        first_table = tables[0]
        return (
            f"Formato identificado: {result.get('source_type')} | "
            f"Entidade: {result.get('selected_entity')} | "
            f"Linhas lidas: {first_table.get('row_count')} | "
            f"Colunas: {first_table.get('column_count')}"
        )

    return (
        f"Formato identificado: {result.get('source_type')} | "
        f"Entidades encontradas: {len(result.get('available_entities', []))} | "
        "Aguardando selecao do usuario"
    )


def build_mcp_executed_code(tool_name: str, arguments: dict, result: dict) -> str:
    if tool_name == "inspect_data_source":
        entity_name = arguments.get("entity_name")
        if entity_name:
            return (
                "from src.estudos_mcp.ingestion import build_data_source_profile\n\n"
                f"profile = build_data_source_profile(file_path={arguments.get('file_path')!r}, entity_name={entity_name!r})\n"
                "result = profile.model_dump()"
            )
        return (
            "from src.estudos_mcp.ingestion import build_data_source_profile\n\n"
            f"profile = build_data_source_profile(file_path={arguments.get('file_path')!r})\n"
            "result = profile.model_dump()"
        )

    if tool_name == "run_grouped_analysis_tool":
        date_column = result.get("date_column")
        value_column = result.get("value_column", "valor")
        group_columns = result.get("group_columns", [])
        derived_features = result.get("derived_features", [])
        entity_name = arguments.get("entity_name")
        entity_argument = f", entity_name={entity_name!r}" if entity_name else ""

        lines = [
            "from src.estudos_mcp.ingestion import detect_file_format, read_tabular_source",
            "import pandas as pd",
            "",
            f"source_type = detect_file_format({arguments.get('file_path')!r})",
            f"_, dataframe = read_tabular_source({arguments.get('file_path')!r}, source_type{entity_argument})",
            f"dataframe[{value_column!r}] = pd.to_numeric(dataframe[{value_column!r}], errors='coerce')",
            f"dataframe = dataframe.dropna(subset=[{value_column!r}])",
        ]

        if date_column and "mes_referencia" in derived_features:
            lines += [
                f"dataframe[{date_column!r}] = pd.to_datetime(dataframe[{date_column!r}], errors='coerce')",
                f"dataframe = dataframe.dropna(subset=[{date_column!r}])",
                f"dataframe['mes_referencia'] = dataframe[{date_column!r}].dt.to_period('M').astype(str)",
            ]

        lines += [
            f"grouped = dataframe.groupby({group_columns!r}, dropna=False)[{value_column!r}]"
            ".agg(['sum', 'mean', 'count']).reset_index()",
            "grouped = grouped.rename(columns={'sum': 'valor_total', 'mean': 'valor_medio', 'count': 'quantidade_registros'})",
        ]

        return "\n".join(lines)

    return (
        f"# Tool chamada: {tool_name}\n"
        f"arguments = {json.dumps(arguments, ensure_ascii=False, indent=2)}"
    )


def execute_mcp_tool(
    tool_name: str,
    arguments: dict,
    cache_identifier: str | None = None,
    chat_anchor_index: int = 0,
) -> dict:
    if cache_identifier:
        cached_result = st.session_state.selected_profile_payloads.get(cache_identifier)
        if cached_result is not None:
            return cached_result

    result = call_mcp_tool(tool_name, arguments)

    entry = {
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "tool_name": tool_name,
        "arguments": {
            key: Path(value).name if key == "file_path" else value
            for key, value in arguments.items()
        },
        "chat_anchor_index": chat_anchor_index,
        "summary": build_mcp_summary(tool_name, result),
        "executed_code": build_mcp_executed_code(tool_name, arguments, result),
        "result": result,
    }
    st.session_state.mcp_history.append(entry)

    if cache_identifier:
        st.session_state.selected_profile_payloads[cache_identifier] = result

    return result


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


def render_mcp_history() -> None:
    if not st.session_state.mcp_history:
        return


def render_single_mcp_entry(entry: dict) -> None:
    with st.chat_message("assistant"):
        st.markdown(f"**MCP executado:** {entry['tool_name']}")
        st.caption(f"Horario: {entry['timestamp']}")
        st.markdown(entry["summary"])
        with st.expander("Ver codigo executado"):
            st.code(entry["executed_code"], language="python")
        with st.expander("Expandir JSON do MCP"):
            st.json(
                {
                    "tool_name": entry["tool_name"],
                    "arguments": entry["arguments"],
                    "result": entry["result"],
                }
            )


def render_conversation_timeline() -> None:
    initial_mcp_entries = [entry for entry in st.session_state.mcp_history if entry["chat_anchor_index"] == 0]
    for entry in initial_mcp_entries:
        render_single_mcp_entry(entry)

    for message_index, message in enumerate(st.session_state.chat_history, start=1):
        with st.chat_message(message.role):
            st.markdown(message.content)

        anchored_entries = [
            entry for entry in st.session_state.mcp_history if entry["chat_anchor_index"] == message_index
        ]
        for entry in anchored_entries:
            render_single_mcp_entry(entry)


def render_analysis_result() -> None:
    analysis_result = st.session_state.latest_analysis_result
    if not analysis_result or analysis_result.get("status") != "executed":
        return

    st.subheader("Resultado da analise executada")
    summary = analysis_result.get("summary", {})
    col1, col2, col3 = st.columns(3)
    col1.metric("Linhas de entrada", summary.get("input_row_count", 0))
    col2.metric("Linhas agregadas", summary.get("output_row_count", 0))
    col3.metric("Outliers detectados", summary.get("outlier_count", 0))

    result_rows = analysis_result.get("result_rows", [])
    if result_rows:
        st.dataframe(pd.DataFrame(result_rows), use_container_width=True)

    top_outliers = analysis_result.get("top_outliers", [])
    if top_outliers:
        with st.expander("Top outliers"):
            st.dataframe(pd.DataFrame(top_outliers), use_container_width=True)


def render_chat(profile_data) -> None:
    st.subheader("Interacao com o agente")
    st.caption("Os prompts do agente estao em arquivos .md dentro da pasta prompts.")

    render_conversation_timeline()

    user_prompt = st.chat_input("Pergunte ao agente o que voce quer investigar nessa base")

    if user_prompt:
        user_message = ChatMessage(role="user", content=user_prompt)
        st.session_state.chat_history.append(user_message)

        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Consultando o agente..."):
                try:
                    graph_result = agent_graph.invoke({
                        "user_request": user_prompt,
                        "profile_dict": profile_data.model_dump(),
                        "file_path": st.session_state.current_temp_path,
                        "entity_name": profile_data.selected_entity,
                        "chat_history": [m.model_dump() for m in st.session_state.chat_history[:-1]],
                        "execution_result": None,
                        "mcp_calls": [],
                        "response": "",
                    })

                    # Registra chamadas MCP que aconteceram dentro do grafo
                    for mcp_call in graph_result.get("mcp_calls") or []:
                        entry = {
                            "timestamp": mcp_call["timestamp"],
                            "tool_name": mcp_call["tool_name"],
                            "arguments": {
                                key: Path(value).name if key == "file_path" else value
                                for key, value in mcp_call["arguments"].items()
                            },
                            "chat_anchor_index": len(st.session_state.chat_history),
                            "summary": build_mcp_summary(mcp_call["tool_name"], mcp_call["result"]),
                            "executed_code": build_mcp_executed_code(
                                mcp_call["tool_name"], mcp_call["arguments"], mcp_call["result"]
                            ),
                            "result": mcp_call["result"],
                        }
                        st.session_state.mcp_history.append(entry)

                    execution_result = graph_result.get("execution_result")
                    if execution_result and execution_result.get("status") == "executed":
                        st.session_state.latest_analysis_result = execution_result

                    answer = graph_result["response"]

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
    current_upload_identifier = build_upload_key(uploaded_source_file)
    if st.session_state.current_upload_key != current_upload_identifier:
        reset_upload_session(current_upload_identifier)

    temp_path = persist_uploaded_file(uploaded_source_file)
    st.session_state.current_temp_path = temp_path

    if st.session_state.initial_profile_payload is None:
        st.session_state.initial_profile_payload = execute_mcp_tool(
            "inspect_data_source",
            {"file_path": temp_path},
            chat_anchor_index=0,
        )

    initial_profile = DataSourceProfile.model_validate(st.session_state.initial_profile_payload)

    if initial_profile.requires_user_selection:
        entity_name = st.selectbox(
            initial_profile.selection_label,
            options=initial_profile.available_entities,
            index=None,
            placeholder="Selecione uma opcao",
        )
        if entity_name:
            selected_entity_cache_identifier = f"inspect_data_source:{entity_name}"
            selected_profile = DataSourceProfile.model_validate(
                execute_mcp_tool(
                    "inspect_data_source",
                    {"file_path": temp_path, "entity_name": entity_name},
                    cache_identifier=selected_entity_cache_identifier,
                    chat_anchor_index=0,
                )
            )
            render_profile(selected_profile)
            render_analysis_result()
            render_chat(selected_profile)
    else:
        render_profile(initial_profile)
        render_analysis_result()
        render_chat(initial_profile)