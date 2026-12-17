from __future__ import annotations
import asyncio, json
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_SERVER_URL = "http://127.0.0.1:8100/mcp"


async def _call_tool_async(tool_name: str, arguments: dict[str, Any]) -> Any:
    async with streamable_http_client(MCP_SERVER_URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            if result.is_error:
                error_text = result.content[0].text if result.content else "unknown MCP tool error"
                raise RuntimeError(f"MCP tool '{tool_name}' failed: {error_text}")
            sc = result.structured_content
            if sc is not None:
                return sc["result"] if "result" in sc else sc
            if result.content:
                return json.loads(result.content[0].text)
            return None


def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    return asyncio.run(_call_tool_async(tool_name, arguments))
