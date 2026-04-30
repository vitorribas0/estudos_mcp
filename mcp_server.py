from __future__ import annotations

from fastmcp import FastMCP

from src.estudos_mcp.analytics import run_grouped_analysis
from src.estudos_mcp.ingestion import (
    build_data_source_profile,
    detect_file_format,
    list_source_entities,
)


mcp = FastMCP("estudos-mcp")


@mcp.tool
def detect_source_format(file_path: str) -> str:
    """Detecta o tipo da fonte enviada pelo usuario."""
    return detect_file_format(file_path)


@mcp.tool
def get_source_entities(file_path: str) -> dict:
    """Lista abas ou tabelas disponiveis para a fonte informada."""
    return list_source_entities(file_path)


@mcp.tool
def inspect_data_source(file_path: str, entity_name: str | None = None) -> dict:
    """Gera preview, schema e profiling basico da fonte ou entidade selecionada."""
    return build_data_source_profile(file_path, entity_name=entity_name).model_dump()


@mcp.tool
def run_grouped_analysis_tool(file_path: str, user_request: str, entity_name: str | None = None) -> dict:
    """Executa um agrupamento temporal e uma deteccao simples de outliers para pedidos suportados."""
    return run_grouped_analysis(file_path, user_request, entity_name=entity_name)


@mcp.resource("config://capabilities")
def capabilities() -> dict:
    return {
        "tools": [
            "detect_source_format",
            "get_source_entities",
            "inspect_data_source",
            "run_grouped_analysis_tool",
        ],
        "supports": ["csv", "excel", "sqlite"],
    }


if __name__ == "__main__":
    mcp.run()