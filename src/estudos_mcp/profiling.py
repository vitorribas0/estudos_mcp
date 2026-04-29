from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api.types import (
    is_datetime64_any_dtype,
    is_numeric_dtype,
    is_object_dtype,
)

from .models import ColumnProfile, TableProfile


PREVIEW_ROWS = 20
SAMPLE_VALUES = 5


def infer_semantic_role(series: pd.Series) -> str:
    normalized_name = series.name.lower()

    if is_numeric_dtype(series):
        if any(token in normalized_name for token in ("valor", "amount", "total", "gasto", "preco", "price")):
            return "metric"
        return "metric"

    if is_datetime64_any_dtype(series):
        return "datetime"

    if any(token in normalized_name for token in ("data", "date", "periodo", "mes", "ano")):
        return "datetime"

    if any(token in normalized_name for token in ("id", "codigo", "code", "documento", "nf")):
        return "identifier"

    if is_object_dtype(series):
        return "category"

    return "unknown"


def build_column_profile(series: pd.Series) -> ColumnProfile:
    clean_series = series.dropna()
    sample_values = [str(value) for value in clean_series.head(SAMPLE_VALUES).tolist()]
    stats: dict[str, Any] = {}

    if is_numeric_dtype(series):
        stats = {
            "min": None if clean_series.empty else float(clean_series.min()),
            "max": None if clean_series.empty else float(clean_series.max()),
            "mean": None if clean_series.empty else float(clean_series.mean()),
            "std": None if clean_series.empty else float(clean_series.std()) if len(clean_series) > 1 else 0.0,
        }
    elif is_datetime64_any_dtype(series):
        stats = {
            "min": None if clean_series.empty else str(clean_series.min()),
            "max": None if clean_series.empty else str(clean_series.max()),
        }

    return ColumnProfile(
        name=str(series.name),
        dtype=str(series.dtype),
        semantic_role=infer_semantic_role(series),
        null_count=int(series.isna().sum()),
        null_ratio=float(series.isna().mean()) if len(series) else 0.0,
        unique_count=int(series.nunique(dropna=True)),
        sample_values=sample_values,
        stats=stats,
    )


def build_table_profile(table_name: str, dataframe: pd.DataFrame) -> TableProfile:
    preview = dataframe.head(PREVIEW_ROWS).astype(object).where(pd.notna(dataframe.head(PREVIEW_ROWS)), None)
    columns = [build_column_profile(dataframe[column]) for column in dataframe.columns]

    return TableProfile(
        name=table_name,
        row_count=int(len(dataframe)),
        column_count=int(len(dataframe.columns)),
        columns=columns,
        preview=preview.to_dict(orient="records"),
    )