"""Tests for appointment cancellation behavior and state preservation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.models import AppointmentStatus
from app.service import AppointmentNotFoundError, AppointmentService
from app.store import AppointmentStore


def test_active_appointment_cancellation_succeeds_and_retains_record(
    client: TestClient, store: AppointmentStore
) -> None:
    created = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    assert created.status_code == 201
    appt_id = created.json()["appointment_id"]

    cancelled = client.post(f"/appointments/{appt_id}/cancel")
    assert cancelled.status_code == 200
    body = cancelled.json()
    assert body["appointment_id"] == appt_id
    assert body["status"] == "CANCELLED"
    assert body["cancelled_at"] is not None

    stored = store.get(appt_id)
    assert stored is not None
    assert stored.status == AppointmentStatus.CANCELLED
    assert stored.cancelled_at is not None
    assert store.count() == 1


def test_missing_appointment_cancellation_returns_404(
    client: TestClient, store: AppointmentStore
) -> None:
    response = client.post("/appointments/non-existent-id/cancel")
    assert response.status_code == 404
    assert "detail" in response.json()
    assert store.count() == 0


def test_repeated_cancellation_returns_409_and_preserves_state(
    client: TestClient, store: AppointmentStore
) -> None:
    created = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    appt_id = created.json()["appointment_id"]

    first_cancel = client.post(f"/appointments/{appt_id}/cancel")
    assert first_cancel.status_code == 200
    first_stored = store.get(appt_id)
    assert first_stored is not None

    second_cancel = client.post(f"/appointments/{appt_id}/cancel")
    assert second_cancel.status_code == 409
    assert "detail" in second_cancel.json()

    second_stored = store.get(appt_id)
    assert second_stored == first_stored
    assert store.count() == 1


def test_cancelling_one_provider_does_not_affect_another_provider(
    client: TestClient, store: AppointmentStore
) -> None:
    resp_a = client.post(
        "/appointments",
        json={
            "provider_id": "provider-A",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    resp_b = client.post(
        "/appointments",
        json={
            "provider_id": "provider-B",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    id_a = resp_a.json()["appointment_id"]
    id_b = resp_b.json()["appointment_id"]

    cancel_a = client.post(f"/appointments/{id_a}/cancel")
    assert cancel_a.status_code == 200

    stored_a = store.get(id_a)
    stored_b = store.get(id_b)
    assert stored_a is not None and stored_a.status == AppointmentStatus.CANCELLED
    assert stored_b is not None and stored_b.status == AppointmentStatus.ACTIVE


def test_blank_appointment_id_cancel_raises_not_found(
    service: AppointmentService, store: AppointmentStore
) -> None:
    with pytest.raises(AppointmentNotFoundError):
        service.cancel_appointment("   ")
    assert store.count() == 0
