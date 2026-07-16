"""Safe backend calls to MCP tools."""

from dataclasses import dataclass
import logging
from typing import Any

from .mcp_results import unwrap_mcp_result
from .tool_registry import get_tool

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MCPToolError:
    """A safe error value for a failed MCP/server/provider call."""

    tool_name: str


async def invoke_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> Any | MCPToolError:
    """Invoke, decode, and safely contain one MCP tool call."""
    try:
        result = await get_tool(tool_name).ainvoke(arguments)
        return unwrap_mcp_result(result)
    except Exception:
        logger.exception("MCP tool call failed: %s", tool_name)
        return MCPToolError(tool_name=tool_name)
