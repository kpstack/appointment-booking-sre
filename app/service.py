"""Business logic for appointment booking, overlap detection, and cancellation."""

from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from datetime import UTC, datetime

from app.models import (
    Appointment,
    AppointmentStatus,
    parse_and_normalize_utc,
    validate_provider_id,
)
from app.store import AppointmentStore

logger = logging.getLogger(__name__)


class BookingError(Exception):
    """Base exception for appointment service domain errors."""


class DomainValidationError(BookingError):
    """Raised when domain-level input validation fails."""


class BookingConflictError(BookingError):
    """Raised when a requested interval overlaps an active booking for the provider."""


class AppointmentNotFoundError(BookingError):
    """Raised when an appointment ID cannot be found."""


class AlreadyCancelledError(BookingError):
    """Raised when attempting to cancel an already-cancelled appointment."""


def intervals_overlap(
    existing_start: datetime,
    existing_end: datetime,
    requested_start: datetime,
    requested_end: datetime,
) -> bool:
    """Return True if half-open intervals [start, end) overlap.

    Invariant:
        existing.start_time < requested.end_time
        AND requested.start_time < existing.end_time
    """
    return existing_start < requested_end and requested_start < existing_end


class AppointmentService:
    """Service layer coordinating validation, conflict detection, and persistence."""

    def __init__(self, store: AppointmentStore) -> None:
        self._store = store

    def book_appointment(
        self,
        provider_id: str,
        start_time: datetime | str,
        end_time: datetime | str,
    ) -> Appointment:
        """Validate input, check active provider conflicts atomically, and book."""
        try:
            cleaned_provider_id = validate_provider_id(provider_id)
            start_utc = parse_and_normalize_utc(start_time, field_name="start_time")
            end_utc = parse_and_normalize_utc(end_time, field_name="end_time")
        except ValueError as exc:
            raise DomainValidationError(str(exc)) from exc

        if end_utc <= start_utc:
            raise DomainValidationError(
                "end_time must be strictly greater than start_time"
            )

        with self._store.lock_guard():
            active_appointments = self._store.iter_active_for_provider_unlocked(
                cleaned_provider_id
            )
            for existing in active_appointments:
                if intervals_overlap(
                    existing.start_time,
                    existing.end_time,
                    start_utc,
                    end_utc,
                ):
                    logger.info(
                        "Booking conflict for provider=%s requested=[%s, %s) "
                        "existing_id=%s",
                        cleaned_provider_id,
                        start_utc.isoformat(),
                        end_utc.isoformat(),
                        existing.appointment_id,
                    )
                    raise BookingConflictError(
                        f"Provider '{cleaned_provider_id}' already has an active "
                        f"overlapping appointment ({existing.appointment_id})"
                    )

            appointment = Appointment(
                appointment_id=str(uuid.uuid4()),
                provider_id=cleaned_provider_id,
                start_time=start_utc,
                end_time=end_utc,
                status=AppointmentStatus.ACTIVE,
                created_at=datetime.now(UTC),
                cancelled_at=None,
            )
            self._store.add_unlocked(appointment)
            logger.info(
                "Booked appointment_id=%s provider=%s interval=[%s, %s)",
                appointment.appointment_id,
                appointment.provider_id,
                appointment.start_time.isoformat(),
                appointment.end_time.isoformat(),
            )
            return replace(appointment)

    def cancel_appointment(self, appointment_id: str) -> Appointment:
        """Cancel an existing active appointment thread-safely.

        Preserves the appointment record in memory with CANCELLED status.
        """
        cleaned_id = appointment_id.strip() if isinstance(appointment_id, str) else ""
        if not cleaned_id:
            raise AppointmentNotFoundError("Appointment ID must not be blank")

        with self._store.lock_guard():
            appointment = self._store.get_unlocked(cleaned_id)
            if appointment is None:
                logger.info(
                    "Cancel requested for missing appointment_id=%s", cleaned_id
                )
                raise AppointmentNotFoundError(
                    f"Appointment '{cleaned_id}' was not found"
                )

            if appointment.status == AppointmentStatus.CANCELLED:
                logger.info(
                    "Cancel requested for already-cancelled appointment_id=%s",
                    cleaned_id,
                )
                raise AlreadyCancelledError(
                    f"Appointment '{cleaned_id}' is already cancelled"
                )

            appointment.status = AppointmentStatus.CANCELLED
            appointment.cancelled_at = datetime.now(UTC)
            logger.info("Cancelled appointment_id=%s", cleaned_id)
            return replace(appointment)
