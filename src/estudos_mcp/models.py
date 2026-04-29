from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ColumnProfile(BaseModel):
    name: str
    dtype: str
    semantic_role: Literal[
        "metric",
        "datetime",
        "category",
        "identifier",
        "unknown",
    ] = "unknown"
    null_count: int
    null_ratio: float
    unique_count: int
    sample_values: list[str] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)


class TableProfile(BaseModel):
    name: str
    row_count: int
    column_count: int
    columns: list[ColumnProfile]
    preview: list[dict[str, Any]]


class DataSourceProfile(BaseModel):
    source_name: str
    source_type: Literal["csv", "excel", "sqlite"]
    selected_entity: str | None = None
    available_entities: list[str] = Field(default_factory=list)
    requires_user_selection: bool = False
    selection_label: str | None = None
    tables: list[TableProfile] = Field(default_factory=list)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str