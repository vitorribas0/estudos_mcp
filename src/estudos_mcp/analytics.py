from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd

from .ingestion import build_data_source_profile, detect_file_format, read_tabular_source


REQUEST_TIME_KEYWORDS = (
    "mes",
    "mês",
    "mensal",
    "month",
    "monthly",
    "data",
    "date",
    "periodo",
    "período",
    "ano",
    "year",
    "temporal",
    "tempo",
)

REQUEST_ACTION_KEYWORDS = (
    "agrupar",
    "agrupamento",
    "gasto",
    "gastos",
    "despesa",
    "despesas",
    "pode fazer",
    "faça",
    "faca",
    "executa",
    "execute",
    "rode",
    "soma",
    "somar",
    "total",
    "mostre",
    "mostra",
    "distribuicao",
    "distribuição",
)


def _normalize(text: str) -> str:
    """Remove acentos e converte para minusculo para comparacao."""
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode("ascii").lower()


def should_execute_analysis(user_request: str) -> bool:
    normalized_request = _normalize(user_request)
    return any(_normalize(keyword) in normalized_request for keyword in REQUEST_ACTION_KEYWORDS)


def _user_wants_time_grouping(request: str) -> bool:
    """Retorna True somente se o usuario mencionou dimensao temporal no pedido."""
    normalized = _normalize(request)
    return any(_normalize(kw) in normalized for kw in REQUEST_TIME_KEYWORDS)


def _find_date_column(columns: list[dict], request: str) -> str | None:
    """Retorna coluna de data apenas se o usuario pediu agrupamento temporal."""
    if not _user_wants_time_grouping(request):
        return None

    normalized_request = _normalize(request)
    # Preferencia por coluna mencionada explicitamente no pedido
    for column in columns:
        if column["semantic_role"] == "datetime" and _normalize(column["name"]) in normalized_request:
            return column["name"]

    # Fallback: primeira coluna de data disponivel
    for column in columns:
        if column["semantic_role"] == "datetime":
            return column["name"]
    return None


def _find_value_column(columns: list[dict], request: str) -> str | None:
    request_lower = request.lower()
    priority_tokens = ("valor", "gasto", "despesa", "amount", "total", "price", "preco")

    for column in columns:
        column_name = column["name"].lower()
        if column_name in request_lower and column["semantic_role"] == "metric":
            return column["name"]

    for column in columns:
        column_name = column["name"].lower()
        if column["semantic_role"] == "metric" and any(token in column_name for token in priority_tokens):
            return column["name"]

    for column in columns:
        if column["semantic_role"] == "metric":
            return column["name"]
    return None


def _find_group_columns(columns: list[dict], request: str, excluded_columns: set[str]) -> list[str]:
    normalized_request = _normalize(request)
    group_columns: list[str] = []

    for column in columns:
        column_name = column["name"]
        normalized_name = _normalize(column_name)
        if column_name in excluded_columns:
            continue
        if column["semantic_role"] not in {"category", "identifier"}:
            continue
        if normalized_name in normalized_request:
            group_columns.append(column_name)

    return group_columns


def _find_best_category_column(columns: list[dict], excluded: set[str]) -> str | None:
    """Fallback: retorna a melhor coluna categorica quando nenhuma foi mencionada explicitamente."""
    for column in columns:
        if column["name"] in excluded:
            continue
        if column["semantic_role"] == "category" and column.get("unique_count", 9999) <= 50:
            return column["name"]
    return None


def run_grouped_analysis(file_path: str, user_request: str, entity_name: str | None = None) -> dict:
    if not should_execute_analysis(user_request):
        return {
            "status": "unsupported",
            "reason": "O pedido atual nao foi reconhecido como um agrupamento executavel.",
            "user_request": user_request,
        }

    profile = build_data_source_profile(file_path, entity_name=entity_name)
    if not profile.tables:
        return {
            "status": "needs_selection",
            "reason": "A fonte exige selecao de aba ou tabela antes da execucao.",
            "available_entities": profile.available_entities,
            "user_request": user_request,
        }

    table = profile.tables[0]
    columns = [column.model_dump() for column in table.columns]
    date_column = _find_date_column(columns, user_request)
    value_column = _find_value_column(columns, user_request)

    if not value_column:
        return {
            "status": "unsupported",
            "reason": "Nao foi possivel inferir a coluna de valor para executar a analise.",
            "user_request": user_request,
            "available_columns": [column["name"] for column in columns],
        }

    excluded_columns: set[str] = {col for col in [date_column, value_column] if col}
    category_columns = _find_group_columns(columns, user_request, excluded_columns)

    # Fallback: nenhuma coluna categorica mencionada explicitamente
    if not category_columns and not date_column:
        fallback = _find_best_category_column(columns, excluded_columns)
        if fallback:
            category_columns = [fallback]

    if not category_columns and not date_column:
        return {
            "status": "unsupported",
            "reason": "Nao foi possivel inferir colunas de agrupamento para executar a analise.",
            "user_request": user_request,
            "available_columns": [column["name"] for column in columns],
        }

    source_type = detect_file_format(Path(file_path).name)
    selected_entity = profile.selected_entity
    _, dataframe = read_tabular_source(file_path, source_type, selected_entity)

    working_dataframe = dataframe.copy()
    working_dataframe[value_column] = pd.to_numeric(working_dataframe[value_column], errors="coerce")
    working_dataframe = working_dataframe.dropna(subset=[value_column])

    derived_features: list[str] = []
    group_columns: list[str] = []

    if date_column:
        working_dataframe[date_column] = pd.to_datetime(working_dataframe[date_column], errors="coerce")
        working_dataframe = working_dataframe.dropna(subset=[date_column])
        working_dataframe["mes_referencia"] = working_dataframe[date_column].dt.to_period("M").astype(str)
        group_columns.append("mes_referencia")
        derived_features.append("mes_referencia")

    group_columns.extend(category_columns)

    if working_dataframe.empty:
        return {
            "status": "empty",
            "reason": "Nao ha linhas validas apos converter as colunas.",
            "user_request": user_request,
        }

    if date_column and category_columns:
        analysis_type = "time_and_category_grouped_aggregation"
    elif date_column:
        analysis_type = "time_grouped_aggregation"
    else:
        analysis_type = "category_grouped_aggregation"

    grouped = (
        working_dataframe.groupby(group_columns, dropna=False)[value_column]
        .agg(["sum", "mean", "count"])
        .reset_index()
        .rename(
            columns={
                "sum": "valor_total",
                "mean": "valor_medio",
                "count": "quantidade_registros",
            }
        )
    )

    std_value = float(grouped["valor_total"].std()) if len(grouped) > 1 else 0.0
    mean_value = float(grouped["valor_total"].mean()) if len(grouped) else 0.0
    if std_value > 0:
        grouped["z_score"] = (grouped["valor_total"] - mean_value) / std_value
        grouped["outlier_flag"] = grouped["z_score"].abs() >= 2
    else:
        grouped["z_score"] = 0.0
        grouped["outlier_flag"] = False

    grouped = grouped.sort_values("valor_total", ascending=False)
    top_outliers = grouped[grouped["outlier_flag"]].sort_values("z_score", ascending=False).head(10)

    return {
        "status": "executed",
        "analysis_type": analysis_type,
        "user_request": user_request,
        "source_name": profile.source_name,
        "entity_name": selected_entity,
        "date_column": date_column,
        "value_column": value_column,
        "group_columns": group_columns,
        "derived_features": derived_features,
        "summary": {
            "input_row_count": int(len(working_dataframe)),
            "output_row_count": int(len(grouped)),
            "valor_total_somado": float(grouped["valor_total"].sum()),
            "media_valor_total": mean_value,
            "desvio_padrao_valor_total": std_value,
            "outlier_count": int(grouped["outlier_flag"].sum()),
        },
        "result_rows": grouped.round(4).to_dict(orient="records"),
        "top_outliers": top_outliers.round(4).to_dict(orient="records"),
    }