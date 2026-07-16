import os
from pathlib import Path
from typing import Any, List, Optional

import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

HOTEL_API_BASE = os.environ.get("HOTEL_API_BASE", "https://standing-fish-574.convex.site/hotels")
REQUEST_TIMEOUT_SECONDS = float(os.environ.get("PROVIDER_REQUEST_TIMEOUT_SECONDS", "10"))

mcp = FastMCP("hotel-service", host="127.0.0.1", port=8001) 

def _fetch_json(url: str, params: Optional[dict] = None) -> Any:
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()

    except requests.Timeout as error:
        raise RuntimeError("Hotel provider timed out. Please try again shortly.") from error
    except requests.RequestException as error:
        raise RuntimeError("Hotel provider is unavailable. Please try again later.") from error
    except ValueError as error:
        raise RuntimeError("Hotel provider returned invalid data. Please try again later.") from error


def _post_json(url: str, payload: dict) -> dict:
    try:
        response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()
    except requests.Timeout as error:
        raise RuntimeError("Hotel provider timed out. Please try again shortly.") from error
    except requests.RequestException as error:
        raise RuntimeError("Hotel provider is unavailable. Please try again later.") from error
    except ValueError as error:
        raise RuntimeError("Hotel provider returned invalid data. Please try again later.") from error
    
@mcp.tool()
def get_hotels() -> List[dict]:
    """
    Get a list of all available hotels.
    Use this when the user asks to show/list all hotels.
    """
    data = _fetch_json(HOTEL_API_BASE)

    if isinstance(data, dict):
        return data.get("hotels", [])

    return []


@mcp.tool()
def search_hotel(
    city: str,
    checkIn: Optional[str] = None,
    checkOut: Optional[str] = None,
) -> List[dict]:
    """
    Search for hotels by city and optional check-in/check-out dates.

    Args:
        city: Hotel city name. Example: Bangkok, Colombo, Singapore.
        checkIn: Optional check-in date in YYYY-MM-DD format.
        checkOut: Optional check-out date in YYYY-MM-DD format.
    """
    params = {"city": city}

    if checkIn:
        params["checkIn"] = checkIn

    if checkOut:
        params["checkOut"] = checkOut

    data = _fetch_json(f"{HOTEL_API_BASE}/search", params=params)

    if isinstance(data, dict):
        return data.get("hotels", [])

    return []


@mcp.tool()
def book_hotel(
    hotel_id: str,
    guest_name: str,
    guest_email: str,
    check_in_date: str,
    check_out_date: str,
    room_type: str,
) -> dict:
    """Book a hotel room.

    Args:
        hotel_id: ID of the hotel to book
        guest_name: Full name of the guest
        guest_email: Email of the guest
        check_in_date: Check-in date (YYYY-MM-DD)
        check_out_date: Check-out date (YYYY-MM-DD)
        room_type: Type of room (single, double, suite)
    """
    payload = {
        "hotelId": hotel_id,
        "guestName": guest_name,
        "guestEmail": guest_email,
        "checkInDate": check_in_date,
        "checkOutDate": check_out_date,
        "roomType": room_type,
    }
    return _post_json(f"{HOTEL_API_BASE}/book", payload)

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
