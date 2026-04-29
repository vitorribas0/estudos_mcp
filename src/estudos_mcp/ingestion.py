from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .models import DataSourceProfile
from .profiling import build_table_profile


SUPPORTED_EXTENSIONS = {
    ".csv": "csv",
    ".xlsx": "excel",
    ".xls": "excel",
    ".sqlite": "sqlite",
    ".db": "sqlite",
}


def detect_file_format(file_name: str) -> str:
    suffix = Path(file_name).suffix.lower()
    source_type = SUPPORTED_EXTENSIONS.get(suffix)
    if not source_type:
        raise ValueError(f"Formato nao suportado: {suffix or 'desconhecido'}")
    return source_type


def list_excel_entities(file_path: str) -> list[str]:
    return pd.ExcelFile(file_path).sheet_names


def list_sqlite_entities(file_path: str) -> list[str]:
    query = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    with sqlite3.connect(file_path) as connection:
        tables = pd.read_sql_query(query, connection)
    return tables["name"].tolist()


def list_source_entities(file_path: str) -> dict[str, object]:
    source_type = detect_file_format(Path(file_path).name)

    if source_type == "csv":
        file_name = Path(file_path).name
        return {
            "source_type": source_type,
            "available_entities": [file_name],
            "requires_user_selection": False,
            "selection_label": None,
        }

    if source_type == "excel":
        sheet_names = list_excel_entities(file_path)
        return {
            "source_type": source_type,
            "available_entities": sheet_names,
            "requires_user_selection": len(sheet_names) > 1,
            "selection_label": "Selecione a aba que deve ser analisada." if len(sheet_names) > 1 else None,
        }

    table_names = list_sqlite_entities(file_path)
    return {
        "source_type": source_type,
        "available_entities": table_names,
        "requires_user_selection": len(table_names) > 1,
        "selection_label": "Selecione a tabela que deve ser analisada." if len(table_names) > 1 else None,
    }


def read_tabular_source(file_path: str, source_type: str, entity_name: str | None = None) -> tuple[str, pd.DataFrame]:
    if source_type == "csv":
        return Path(file_path).name, pd.read_csv(file_path)

    if source_type == "excel":
        if not entity_name:
            raise ValueError("A aba do Excel precisa ser informada.")
        return entity_name, pd.read_excel(file_path, sheet_name=entity_name)

    if source_type == "sqlite":
        if not entity_name:
            raise ValueError("A tabela do SQLite precisa ser informada.")
        with sqlite3.connect(file_path) as connection:
            dataframe = pd.read_sql_query(f'SELECT * FROM "{entity_name}"', connection)
        return entity_name, dataframe

    raise ValueError(f"Formato nao suportado: {source_type}")


def build_data_source_profile(file_path: str, entity_name: str | None = None) -> DataSourceProfile:
    source_name = Path(file_path).name
    source_type = detect_file_format(source_name)

    if source_type == "csv":
        selected_entity, dataframe = read_tabular_source(file_path, source_type)
        table_profile = build_table_profile(selected_entity, dataframe)
        return DataSourceProfile(
            source_name=source_name,
            source_type=source_type,
            selected_entity=selected_entity,
            available_entities=[selected_entity],
            tables=[table_profile],
        )

    if source_type == "excel":
        sheet_names = list_excel_entities(file_path)
        requires_selection = len(sheet_names) > 1 and entity_name is None
        selected_sheet = entity_name or (sheet_names[0] if len(sheet_names) == 1 else None)
        tables = []
        if selected_sheet:
            _, dataframe = read_tabular_source(file_path, source_type, selected_sheet)
            tables.append(build_table_profile(selected_sheet, dataframe))

        return DataSourceProfile(
            source_name=source_name,
            source_type=source_type,
            selected_entity=selected_sheet,
            available_entities=sheet_names,
            requires_user_selection=requires_selection,
            selection_label="Selecione a aba que deve ser analisada." if requires_selection else None,
            tables=tables,
        )

    table_names = list_sqlite_entities(file_path)
    requires_selection = len(table_names) > 1 and entity_name is None
    selected_table = entity_name or (table_names[0] if len(table_names) == 1 else None)
    tables = []
    if selected_table:
        _, dataframe = read_tabular_source(file_path, source_type, selected_table)
        tables.append(build_table_profile(selected_table, dataframe))

    return DataSourceProfile(
        source_name=source_name,
        source_type=source_type,
        selected_entity=selected_table,
        available_entities=table_names,
        requires_user_selection=requires_selection,
        selection_label="Selecione a tabela que deve ser analisada." if requires_selection else None,
        tables=tables,
    )
