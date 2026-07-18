import json
import os
from urllib.request import Request, urlopen
import gradio as gr

API_BASE = os.environ.get("TRAVEL_PLANNER_API_URL", "http://127.0.0.1:8000")
STREAM_URL = API_BASE.rstrip("/chat").rstrip("/") + "/chat/stream"


def format_flights(flights):
    lines = ["Flights:"]
    for flight in flights:
        id = flight.get("_id", "Unknown ID")
        airline = flight.get("airline", "Unknown Airline")
        flight_number = flight.get("flightNumber", "Unknown Flight Number")
        origin = flight.get("origin", {}).get("airport", "Unknown Origin")
        destination = flight.get("destination", {}).get("airport", "Unknown Destination")
        flight_date = flight.get("flightDate", "Unknown Date")
        departure_time = flight.get("departureTime", "Unknown Departure Time")
        arrival_time = flight.get("arrivalTime", "Unknown Arrival Time")
        price = flight.get("price", "Unknown Price")
        currency = flight.get("currency", "Unknown Currency")
        available_seats = flight.get("availableSeats", "Unknown Available Seats")
        lines.append(
            f"{id}: {airline} {flight_number} from {origin} to {destination} "
            f"on {flight_date} {departure_time} - {arrival_time} "
            f"- {currency} {price} - {available_seats} seats"
        )
    return "\n".join(lines)


def format_hotels(hotels):
    lines = ["Hotels:"]
    for hotel in hotels:
        id = hotel.get("_id", "Unknown ID")
        name = hotel.get("name") or "Unknown Hotel"
        city = hotel.get("city") or hotel.get("location", {}).get("city", "")
        price_per_night = hotel.get("pricePerNight") or "Price not available"
        currency = hotel.get("price") or hotel.get("currency", "")
        lines.append(f"{id}: {name} in {city} - {price_per_night}{currency} per night")
    return "\n".join(lines)


def respond(message, history):
    if history is None:
        history = []

    # Add user message immediately
    history = history + [{"role": "user", "content": message}]
    # Placeholder for the assistant reply being built
    history = history + [{"role": "assistant", "content": ""}]

    payload = json.dumps({"message": message}).encode("utf-8")
    req = Request(STREAM_URL, data=payload, headers={"Content-Type": "application/json"})

    activity_lines = []   # status labels shown above the reply
    reply_tokens = []     # streamed response text

    def current_assistant_text():
        parts = []
        if activity_lines:
            parts.append("*" + " | ".join(activity_lines) + "*")
        if reply_tokens:
            parts.append("".join(reply_tokens))
        return "\n\n".join(parts) if parts else ""

    try:
        with urlopen(req, timeout=60) as response:
            event_type = None
            for raw_line in response:
                line = raw_line.decode("utf-8").rstrip("\r\n")

                if line.startswith("event:"):
                    event_type = line[len("event:"):].strip()

                elif line.startswith("data:"):
                    raw = line[len("data:"):]
                    # Strip exactly one leading space (SSE field separator), preserve the rest
                    data = raw[1:] if raw.startswith(" ") else raw

                    if event_type == "activity":
                        activity_lines.append(data)
                        history[-1]["content"] = current_assistant_text()
                        yield history, history, ""

                    elif event_type == "token":
                        # Decode escaped newlines; \n\n = markdown paragraph break (renders as new line)
                        decoded = data.replace("\\n", "\n\n")
                        reply_tokens.append(decoded)
                        history[-1]["content"] = current_assistant_text()
                        yield history, history, ""

                    elif event_type == "done":
                        try:
                            structured = json.loads(data.replace("\\n", "\n"))
                        except Exception:
                            structured = {}

                        # Build final content: drop activity lines, keep reply + structured data
                        final_parts = ["".join(reply_tokens)]
                        if structured.get("flights"):
                            final_parts.append(format_flights(structured["flights"]))
                        if structured.get("hotels"):
                            final_parts.append(format_hotels(structured["hotels"]))

                        history[-1]["content"] = "\n\n".join(p for p in final_parts if p)
                        yield history, history, ""

                    event_type = None

                elif line == "":
                    event_type = None

    except Exception as exc:
        history[-1]["content"] = f"Error: {exc}"
        yield history, history, ""


def main():
    with gr.Blocks() as demo:
        gr.Markdown(
            "# Travel Planner Chat\nAsk the backend for flights, hotels, or travel plans. ``TRAVEL_PLANNER_API_URL`` can be set to point to your FastAPI server."
        )
        chatbot = gr.Chatbot()
        message = gr.Textbox(label="Your message", placeholder="Find me flights from CAN to HAN on 2025-11-15")
        submit = gr.Button("Send")

        submit.click(respond, inputs=[message, chatbot], outputs=[chatbot, chatbot, message])
        message.submit(respond, inputs=[message, chatbot], outputs=[chatbot, chatbot, message])

    demo.launch()


if __name__ == "__main__":
    main()
