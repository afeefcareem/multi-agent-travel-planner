import json
import os
from urllib.request import Request, urlopen
import gradio as gr

# Point this to your Render-deployed FastAPI URL via HF Space secret
API_URL = os.environ.get("TRAVEL_PLANNER_API_URL", "http://127.0.0.1:8000/chat")


def format_flights(flights):
    lines = ["✈️ **Flights Found:**"]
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
            f"• **{airline} {flight_number}** | {origin} → {destination} | "
            f"{flight_date} {departure_time}–{arrival_time} | "
            f"{currency} {price} | {available_seats} seats available"
        )
    return "\n".join(lines)


def format_hotels(hotels):
    lines = ["🏨 **Hotels Found:**"]
    for hotel in hotels:
        id = hotel.get("_id", "Unknown ID")
        name = hotel.get("name") or "Unknown Hotel"
        city = hotel.get("city") or hotel.get("location", {}).get("city", "")
        price_per_night = hotel.get("pricePerNight") or "Price not available"
        currency = hotel.get("price") or hotel.get("currency", "")
        lines.append(f"• **{name}** in {city} — {price_per_night}{currency}/night")
    return "\n".join(lines)


def call_chat_api(message):
    payload = json.dumps({"message": message}).encode("utf-8")
    request = Request(API_URL, data=payload, headers={"Content-Type": "application/json"})

    try:
        response = urlopen(request, timeout=60)
        data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        return f"⚠️ Error connecting to backend: {exc}\n\nMake sure `TRAVEL_PLANNER_API_URL` is set correctly in your Space secrets."

    chat_text = data.get("response", "No response returned.")
    parts = [chat_text]

    if data.get("flights"):
        parts.append(format_flights(data["flights"]))
    if data.get("hotels"):
        parts.append(format_hotels(data["hotels"]))

    return "\n\n".join(parts)


def respond(message, history):
    if history is None:
        history = []
    answer = call_chat_api(message)
    history = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": answer},
    ]
    return history, history, ""


with gr.Blocks(
    title="✈️ Multi-Agent Travel Planner",
    theme=gr.themes.Soft(primary_hue="blue", secondary_hue="indigo"),
) as demo:
    gr.Markdown(
        """
        # ✈️ Multi-Agent Travel Planner
        Ask me about **flights**, **hotels**, or get a complete **travel plan**!

        *Examples: "Find flights from CAN to HAN on 2025-11-15" · "Show hotels in Bangkok" · "Book flight ABC123 for John Doe"*
        """
    )

    chatbot = gr.Chatbot(height=450, type="messages")
    with gr.Row():
        message = gr.Textbox(
            label="",
            placeholder="Ask me about flights, hotels, or travel plans...",
            scale=9,
            container=False,
        )
        submit = gr.Button("Send ✈️", variant="primary", scale=1)

    submit.click(respond, inputs=[message, chatbot], outputs=[chatbot, chatbot, message])
    message.submit(respond, inputs=[message, chatbot], outputs=[chatbot, chatbot, message])

demo.launch()
