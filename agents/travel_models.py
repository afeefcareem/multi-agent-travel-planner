"""Validated, provider-independent travel records used by the backend."""

from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, ValidationError


class TravelDataValidationError(ValueError):
    """Raised when an MCP tool returns records outside the expected schema."""


class Location(BaseModel):
    model_config = ConfigDict(extra="ignore")

    airport: str | None = None
    city: str | None = None
    country: str | None = None


class Flight(BaseModel):
    """The flight fields this application is allowed to use or return."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str = Field(validation_alias=AliasChoices("_id", "id"), serialization_alias="_id")
    airline: str
    flight_number: str = Field(
        validation_alias=AliasChoices("flightNumber", "flight_number", "flightNo"),
        serialization_alias="flightNumber",
    )
    origin: Location
    destination: Location
    flight_date: str = Field(
        validation_alias=AliasChoices("flightDate", "date", "departure_date"),
        serialization_alias="flightDate",
    )
    departure_time: str | None = Field(default=None, validation_alias=AliasChoices("departureTime", "departure_time"), serialization_alias="departureTime")
    arrival_time: str | None = Field(default=None, validation_alias=AliasChoices("arrivalTime", "arrival_time"), serialization_alias="arrivalTime")
    price: float
    currency: str = "USD"
    available_seats: int | None = Field(default=None, validation_alias=AliasChoices("availableSeats", "available_seats", "seats"), serialization_alias="availableSeats")


class Hotel(BaseModel):
    """The hotel fields this application is allowed to use or return."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str = Field(validation_alias=AliasChoices("_id", "id"), serialization_alias="_id")
    name: str
    city: str
    country: str | None = None
    address: str | None = None
    price_per_night: float = Field(validation_alias=AliasChoices("pricePerNight", "price"), serialization_alias="pricePerNight")
    currency: str = "USD"
    star_rating: int | None = Field(default=None, validation_alias=AliasChoices("starRating", "stars", "rating"), serialization_alias="starRating")
    available_rooms: int | None = Field(default=None, validation_alias=AliasChoices("availableRooms", "available_rooms", "available"), serialization_alias="availableRooms")


def _normalize_records(records: Any, model: type[BaseModel], label: str) -> list[dict]:
    if isinstance(records, dict):
        records = records.get(label, [records])

    if not isinstance(records, list):
        raise TravelDataValidationError(f"The {label} service returned an invalid response.")

    normalized: list[dict] = []
    for record in records:
        try:
            normalized.append(model.model_validate(record).model_dump(by_alias=True, exclude_none=True))
        except ValidationError as error:
            raise TravelDataValidationError(
                f"The {label} service returned an invalid record."
            ) from error

    return normalized


def normalize_flights(records: Any) -> list[dict]:
    return _normalize_records(records, Flight, "flights")


def normalize_hotels(records: Any) -> list[dict]:
    return _normalize_records(records, Hotel, "hotels")
