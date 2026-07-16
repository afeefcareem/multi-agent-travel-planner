# agents/mcp_client.py
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient


load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def get_mcp_client():
    return MultiServerMCPClient({
        "hotel": {
            "url": os.environ.get("HOTEL_MCP_URL", "http://localhost:8001/mcp"),
            "transport": "http",
        },
        "flight": {
            "url": os.environ.get("FLIGHT_MCP_URL", "http://localhost:8002/mcp"),
            "transport": "http",
        },
    })
