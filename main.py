import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from entity import ChatRequest, ChatResponse
from agents.graph import graph
from agents.mcp_client import get_mcp_client
from agents.tool_registry import set_tools, get_tool


conversation_history_messages = []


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
    return await get_tool("get_hotels").ainvoke({})


@app.get("/flights")
async def list_flights():
    return await get_tool("get_flights").ainvoke({})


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


# ---------------------------------------------------------------------------
# Streaming endpoint
# ---------------------------------------------------------------------------

_NODE_LABELS = {
    "router": "Understanding your request...",
    "hotel_node": "Searching hotel suggestions...",
    "flight_node": "Searching flights...",
    "unknown_node": "Thinking...",
    "generate_response": "Generating response...",
}


def _sse(event: str, data: str) -> str:
    """Format a single SSE message. Escape newlines to prevent protocol corruption."""
    safe = data.replace("\n", "\\n")
    return f"event: {event}\ndata: {safe}\n\n"


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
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

    async def event_generator():
        final_state = None
        response_text = ""

        async for event in graph.astream_events(initial_state, version="v2"):
            kind = event.get("event", "")
            name = event.get("name", "")

            # Node started — emit activity label
            if kind == "on_chain_start" and name in _NODE_LABELS:
                # Refine hotel/flight label based on sub_action in the data
                label = _NODE_LABELS[name]
                if name == "hotel_node":
                    input_data = event.get("data", {}).get("input", {})
                    if isinstance(input_data, dict) and input_data.get("sub_action") == "book":
                        label = "Booking hotel..."
                elif name == "flight_node":
                    input_data = event.get("data", {}).get("input", {})
                    if isinstance(input_data, dict) and input_data.get("sub_action") == "book":
                        label = "Booking flight..."
                yield _sse("activity", label)

            # Graph finished — grab final output
            elif kind == "on_chain_end" and name == "LangGraph":
                output = event.get("data", {}).get("output", {})
                if isinstance(output, dict):
                    final_state = output
                    response_text = output.get("response_text", "")

        # Stream the response text token by token (word-level for readability)
        if response_text:
            for word in response_text.split(" "):
                yield _sse("token", word + " ")

        # Emit done event with structured data
        hotels = (final_state or {}).get("hotel_results", []) or []
        flights = (final_state or {}).get("flight_results", []) or []
        done_payload = json.dumps({"hotels": hotels, "flights": flights})
        yield _sse("done", done_payload)

        # Persist conversation
        conversation_history_messages.append((request.message, response_text))

    return StreamingResponse(event_generator(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)