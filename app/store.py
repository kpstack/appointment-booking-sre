"""Thread-safe in-memory appointment store."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

from app.models import Appointment, AppointmentStatus


class AppointmentStore:
    """In-memory dictionary store synchronized with a single-process threading.Lock.

    Methods suffixed with ``_unlocked`` assume the caller already holds
    ``lock_guard()``. All public inspection and mutation helpers acquire the
    lock internally and return defensive copies of ``Appointment`` records.
    """

    def __init__(self) -> None:
        self._appointments: dict[str, Appointment] = {}
        self._lock = threading.Lock()

    @contextmanager
    def lock_guard(self) -> Iterator[None]:
        """Acquire the store's shared lock for an atomic critical section."""
        with self._lock:
            yield

    def iter_active_for_provider_unlocked(self, provider_id: str) -> list[Appointment]:
        """Return defensive copies of active appointments for a provider.

        Caller must hold ``lock_guard()``.
        """
        return [
            replace(appt)
            for appt in self._appointments.values()
            if appt.provider_id == provider_id
            and appt.status == AppointmentStatus.ACTIVE
        ]

    def add_unlocked(self, appointment: Appointment) -> None:
        """Insert a new appointment into the store. Caller must hold lock_guard."""
        self._appointments[appointment.appointment_id] = appointment

    def get_unlocked(self, appointment_id: str) -> Appointment | None:
        """Fetch the mutable stored record by ID. Caller must hold lock_guard."""
        return self._appointments.get(appointment_id)

    def get(self, appointment_id: str) -> Appointment | None:
        """Thread-safely retrieve a copy of an appointment by ID."""
        with self._lock:
            appt = self._appointments.get(appointment_id)
            return replace(appt) if appt is not None else None

    def list_all(self) -> list[Appointment]:
        """Thread-safely retrieve copies of all stored appointments."""
        with self._lock:
            return [replace(appt) for appt in self._appointments.values()]

    def count(self) -> int:
        """Thread-safely return the total number of stored appointments."""
        with self._lock:
            return len(self._appointments)

    def reset(self) -> None:
        """Thread-safely clear all stored appointments (intended for test isolation)."""
        with self._lock:
            self._appointments.clear()
