"""Domain models, request/response schemas, and timestamp validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class AppointmentStatus(str, Enum):
    """Lifecycle status of a stored appointment."""

    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"


def parse_and_normalize_utc(value: Any, field_name: str = "timestamp") -> datetime:
    """Validate an ISO 8601 timezone-aware timestamp and normalize it to UTC.

    Rejects naive timestamps, date-only strings, numeric epochs, and malformed strings.
    """
    if isinstance(value, bool) or not isinstance(value, str | datetime):
        raise ValueError(
            f"{field_name} must be an ISO 8601 timezone-aware timestamp string"
        )

    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise ValueError(f"{field_name} must not be blank")
        # Require a time component ('T', 't', or space) to reject date-only strings.
        if "T" not in raw and "t" not in raw and " " not in raw:
            raise ValueError(
                f"{field_name} must include both date and time in ISO 8601 format"
            )
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise ValueError(
                f"{field_name} must be a valid ISO 8601 timestamp"
            ) from exc
    else:
        dt = value

    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(
            f"{field_name} must be timezone-aware (include 'Z' or a UTC offset)"
        )

    return dt.astimezone(UTC)


def validate_provider_id(value: Any) -> str:
    """Validate that provider_id is a non-blank string and return it stripped."""
    if not isinstance(value, str):
        raise ValueError("provider_id must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("provider_id must not be missing or blank")
    return cleaned


@dataclass
class Appointment:
    """Internal domain representation of an appointment stored in memory."""

    appointment_id: str
    provider_id: str
    start_time: datetime
    end_time: datetime
    status: AppointmentStatus
    created_at: datetime
    cancelled_at: datetime | None = None


class BookingRequest(BaseModel):
    """REST payload for requesting a new appointment booking."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str
    start_time: datetime
    end_time: datetime

    @field_validator("provider_id", mode="before")
    @classmethod
    def _check_provider_id(cls, value: Any) -> str:
        return validate_provider_id(value)

    @field_validator("start_time", mode="before")
    @classmethod
    def _check_start_time(cls, value: Any) -> datetime:
        return parse_and_normalize_utc(value, field_name="start_time")

    @field_validator("end_time", mode="before")
    @classmethod
    def _check_end_time(cls, value: Any) -> datetime:
        return parse_and_normalize_utc(value, field_name="end_time")

    @model_validator(mode="after")
    def _check_interval_order(self) -> BookingRequest:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be strictly greater than start_time")
        return self


class AppointmentResponse(BaseModel):
    """REST response representing a booked or cancelled appointment."""

    appointment_id: str
    provider_id: str
    start_time: datetime
    end_time: datetime
    status: AppointmentStatus
    created_at: datetime
    cancelled_at: datetime | None = None

    @classmethod
    def from_domain(cls, appointment: Appointment) -> AppointmentResponse:
        """Build an API response model from an internal Appointment record."""
        return cls(
            appointment_id=appointment.appointment_id,
            provider_id=appointment.provider_id,
            start_time=appointment.start_time,
            end_time=appointment.end_time,
            status=appointment.status,
            created_at=appointment.created_at,
            cancelled_at=appointment.cancelled_at,
        )


class ErrorResponse(BaseModel):
    """Consistent error payload for domain and HTTP errors."""

    detail: str


class HealthResponse(BaseModel):
    """Minimal service health response."""

    status: str
