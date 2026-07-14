# agents/tool_registry.py
_tools_by_name: dict = {}

def set_tools(tools: list):
    global _tools_by_name
    _tools_by_name = {t.name: t for t in tools}

def get_tool(name: str):
    try:
        return _tools_by_name[name]
    except KeyError as error:
        available = ", ".join(sorted(_tools_by_name)) or "none"
        raise RuntimeError(
            f"MCP tool '{name}' is unavailable. Start the corresponding MCP "
            f"server, then restart the FastAPI backend. Available tools: {available}."
        ) from error
