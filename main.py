from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from entity import ChatRequest, ChatResponse
from agents.graph import graph
from agents.mcp_client import get_mcp_client
from agents.mcp_runtime import MCPToolError, invoke_mcp_tool
from agents.tool_registry import set_tools
from agents.travel_models import TravelDataValidationError, normalize_flights, normalize_hotels


conversation_history_messages = []
REQUIRED_MCP_TOOLS = {
    "get_hotels",
    "search_hotel",
    "book_hotel",
    "get_flights",
    "search_flights",
    "book_flight",
}


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     client = get_mcp_client()
#     all_tools = await client.get_tools()
#     set_tools(all_tools)
#     yield




@asynccontextmanager
async def lifespan(app: FastAPI):
    client = get_mcp_client()
    all_tools = []

    for server_name in client.connections:
        try:
            server_tools = await client.get_tools(server_name=server_name)
            all_tools.extend(server_tools)
        except Exception as e:
            print(f"[startup] Could not load tools from '{server_name}': {e}")

    loaded_names = {tool.name for tool in all_tools}
    missing_tools = REQUIRED_MCP_TOOLS - loaded_names
    if missing_tools:
        missing = ", ".join(sorted(missing_tools))
        raise RuntimeError(
            f"MCP startup failed: required tools are unavailable: {missing}. "
            "Start both MCP servers and check HOTEL_MCP_URL / FLIGHT_MCP_URL."
        )

    set_tools(all_tools)
    yield

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def hello():
    return {"message": "Hello, World!"}


@app.get("/hotels")
async def list_hotels():
    result = await invoke_mcp_tool("get_hotels", {})
    if isinstance(result, MCPToolError):
        raise HTTPException(status_code=503, detail="Hotel service is temporarily unavailable.")
    try:
        return normalize_hotels(result)
    except TravelDataValidationError as error:
        raise HTTPException(status_code=502, detail="Hotel service returned invalid data.") from error


@app.get("/flights")
async def list_flights():
    result = await invoke_mcp_tool("get_flights", {})
    if isinstance(result, MCPToolError):
        raise HTTPException(status_code=503, detail="Flight service is temporarily unavailable.")
    try:
        return normalize_flights(result)
    except TravelDataValidationError as error:
        raise HTTPException(status_code=502, detail="Flight service returned invalid data.") from error


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

    recent_pairs = conversation_history_messages[-3:]
    flattened_messages = []
    for user_msg, assistant_msg in recent_pairs:
        flattened_messages.append(user_msg)
        flattened_messages.append(assistant_msg)
    flattened_messages.append(request.message)

    initial_state = {
        "messages": flattened_messages,
        "intent": "",
        "sub_action": "",
        "city": None,
        "check_in": None,
        "check_out": None,
        "origin": None,
        "destination": None,
        "flight_date": None,
        "hotel_id": None,
        "guest_name": None,
        "guest_email": None,
        "room_type": None,
        "flight_id": None,
        "passenger_name": None,
        "passenger_email": None,
        "hotel_results": [],
        "flight_results": [],
        "response_text": "",
    }

    result = await graph.ainvoke(initial_state)

    response_text = result.get("response_text", "Something went wrong. Please try again.")

    conversation_history_messages.append((request.message, response_text))

    return ChatResponse(
        response=response_text,
        hotels=result.get("hotel_results", []) or None,
        flights=result.get("flight_results", []) or None,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
