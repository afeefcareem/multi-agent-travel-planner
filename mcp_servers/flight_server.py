import os
from pathlib import Path
from typing import Any, List, Optional

import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

FLIGHT_API_BASE = os.environ.get("FLIGHT_API_BASE", "https://standing-fish-574.convex.site/flights")
REQUEST_TIMEOUT_SECONDS = float(os.environ.get("PROVIDER_REQUEST_TIMEOUT_SECONDS", "10"))

mcp = FastMCP("flight-service", host="127.0.0.1", port=8002) 

def _fetch_json(url: str, params: Optional[dict] = None) -> Any:
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()

    except requests.Timeout as error:
        raise RuntimeError("Flight provider timed out. Please try again shortly.") from error
    except requests.RequestException as error:
        raise RuntimeError("Flight provider is unavailable. Please try again later.") from error
    except ValueError as error:
        raise RuntimeError("Flight provider returned invalid data. Please try again later.") from error


def _post_json(url: str, payload: dict) -> dict:
    try:
        response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()
    except requests.Timeout as error:
        raise RuntimeError("Flight provider timed out. Please try again shortly.") from error
    except requests.RequestException as error:
        raise RuntimeError("Flight provider is unavailable. Please try again later.") from error
    except ValueError as error:
        raise RuntimeError("Flight provider returned invalid data. Please try again later.") from error
    
@mcp.tool()
def get_flights() -> List[dict]:
    """
    Get a list of all available flights.
    Use this when the user asks to show/list all flights.
    """
    data = _fetch_json(FLIGHT_API_BASE)

    if isinstance(data, dict):
        return data.get("flights", [])

    return []


@mcp.tool()
def search_flights(
    origin: str,
    destination: str,
    date: Optional[str] = None,
) -> List[dict]:
    """
    Search for flights by origin, destination, and optional travel date.

    Args:
        origin: Flight origin city or airport code. Example: CMB, Bangkok.
        destination: Flight destination city or airport code. Example: BKK, Singapore.
        date: Optional flight date in YYYY-MM-DD format.
    """

    if origin and len(origin) == 3 and origin.isalpha():
        normalized_origin = origin.upper()
    else:
        normalized_origin = origin

    if destination and len(destination) == 3 and destination.isalpha():
        normalized_destination = destination.upper()
    else:
        normalized_destination = destination

    params = {
        "origin": normalized_origin,
        "destination": normalized_destination,
    }

    if date:
        params["date"] = date

    data = _fetch_json(f"{FLIGHT_API_BASE}/search", params=params)

    if isinstance(data, dict):
        return data.get("flights", [])

    return []

@mcp.tool()
def book_flight(flight_id: str, passenger_name: str, passenger_email: str) -> dict:
    """Book a flight ticket.

    Args:
        flight_id: ID of the flight to book
        passenger_name: Full name of the passenger
        passenger_email: Email of the passenger
    """
    payload = {
        "flightId": flight_id,
        "passengerName": passenger_name,
        "passengerEmail": passenger_email,
    }
    return _post_json(f"{FLIGHT_API_BASE}/book", payload)

# mcp_servers/flight_server.py
if __name__ == "__main__":
    mcp.run(transport="streamable-http")
