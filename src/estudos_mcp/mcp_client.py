from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastmcp import Client


SERVER_PATH = Path(__file__).resolve().parents[2] / "mcp_server.py"


def _normalize_tool_result(result: Any) -> Any:
    data = getattr(result, "data", result)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        return data[0]
    return data


async def _call_tool_async(tool_name: str, arguments: dict[str, Any]) -> Any:
    async with Client(str(SERVER_PATH)) as client:
        result = await client.call_tool(tool_name, arguments)
    return _normalize_tool_result(result)


def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_call_tool_async(tool_name, arguments))
    finally:
        loop.close()