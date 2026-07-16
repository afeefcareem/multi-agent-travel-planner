"""Convert LangChain MCP tool output into application data.

The LangChain MCP adapter represents an MCP text response as a content block,
for example ``{"type": "text", "text": "{...}"}``. Agent nodes should use
the decoded JSON dictionaries rather than these transport wrappers.
"""

import json
from typing import Any


class MCPResultDecodeError(ValueError):
    """Raised when an MCP text block cannot be decoded as the expected JSON."""


def unwrap_mcp_result(result: Any) -> Any:
    """Decode JSON stored in MCP text-content blocks.

    A result with multiple flights or hotels is commonly returned as a list of
    text blocks, one block per record. The returned value is then a normal list
    of dictionaries suitable for the rest of the application.
    """
    if not isinstance(result, list):
        return result

    decoded_items: list[Any] = []
    for item in result:
        if not (
            isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        ):
            decoded_items.append(item)
            continue

        try:
            decoded = json.loads(item["text"])
        except json.JSONDecodeError as error:
            raise MCPResultDecodeError("MCP returned a non-JSON text response.") from error

        if isinstance(decoded, list):
            decoded_items.extend(decoded)
        else:
            decoded_items.append(decoded)

    return decoded_items
