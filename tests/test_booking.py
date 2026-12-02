"""Tests for appointment booking, overlap invariants, and UTC normalization."""

from __future__ import annotations

import sys
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.models import AppointmentStatus
from app.store import AppointmentStore


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_valid_appointment_booking_succeeds(
    client: TestClient, store: AppointmentStore
) -> None:
    payload = {
        "provider_id": "provider-001",
        "start_time": "2026-12-02T09:00:00Z",
        "end_time": "2026-12-02T10:00:00Z",
    }

    response = client.post("/appointments", json=payload)
    assert response.status_code == 201

    body = response.json()
    assert body["appointment_id"]
    assert body["provider_id"] == "provider-001"
    assert body["status"] == "ACTIVE"
    assert body["cancelled_at"] is None
    parsed_start = datetime.fromisoformat(body["start_time"].replace("Z", "+00:00"))
    parsed_end = datetime.fromisoformat(body["end_time"].replace("Z", "+00:00"))
    assert parsed_start == datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
    assert parsed_end == datetime(2026, 12, 2, 10, 0, tzinfo=UTC)

    stored = store.get(body["appointment_id"])
    assert stored is not None
    assert stored.provider_id == "provider-001"
    assert stored.status == AppointmentStatus.ACTIVE
    assert stored.start_time == datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
    assert stored.end_time == datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
    assert store.count() == 1


@pytest.mark.parametrize(
    ("req_start", "req_end"),
    [
        ("2026-12-02T09:30:00Z", "2026-12-02T10:30:00Z"),  # overlaps end
        ("2026-12-02T08:30:00Z", "2026-12-02T09:30:00Z"),  # overlaps start
        ("2026-12-02T09:15:00Z", "2026-12-02T09:45:00Z"),  # strictly inside
        ("2026-12-02T08:30:00Z", "2026-12-02T10:30:00Z"),  # encloses existing
        ("2026-12-02T09:00:00Z", "2026-12-02T10:00:00Z"),  # identical interval
    ],
)
def test_same_provider_overlapping_appointment_is_rejected(
    client: TestClient,
    store: AppointmentStore,
    req_start: str,
    req_end: str,
) -> None:
    first = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    assert first.status_code == 201
    snapshot_before = store.list_all()

    conflict = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": req_start,
            "end_time": req_end,
        },
    )
    assert conflict.status_code == 409
    assert "detail" in conflict.json()
    assert store.list_all() == snapshot_before


def test_different_provider_overlapping_appointment_succeeds(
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
            "start_time": "2026-12-02T09:30:00Z",
            "end_time": "2026-12-02T10:30:00Z",
        },
    )
    assert resp_a.status_code == 201
    assert resp_b.status_code == 201

    all_appointments = store.list_all()
    assert len(all_appointments) == 2
    assert {a.provider_id for a in all_appointments} == {"provider-A", "provider-B"}


def test_back_to_back_appointments_succeed(
    client: TestClient, store: AppointmentStore
) -> None:
    base = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    after = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T10:00:00Z",
            "end_time": "2026-12-02T11:00:00Z",
        },
    )
    before = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T08:00:00Z",
            "end_time": "2026-12-02T09:00:00Z",
        },
    )

    assert base.status_code == 201
    assert after.status_code == 201
    assert before.status_code == 201
    assert store.count() == 3


def test_cancelled_appointment_does_not_block_new_appointment(
    client: TestClient, store: AppointmentStore
) -> None:
    first = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    assert first.status_code == 201
    first_id = first.json()["appointment_id"]

    cancelled = client.post(f"/appointments/{first_id}/cancel")
    assert cancelled.status_code == 200

    rebooked = client.post(
        "/appointments",
        json={
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
    )
    assert rebooked.status_code == 201
    second_id = rebooked.json()["appointment_id"]
    assert second_id != first_id

    first_stored = store.get(first_id)
    second_stored = store.get(second_id)
    assert first_stored is not None
    assert second_stored is not None
    assert first_stored.status == AppointmentStatus.CANCELLED
    assert second_stored.status == AppointmentStatus.ACTIVE
    assert store.count() == 2


def test_utc_normalization_and_cross_timezone_overlap_detection(
    client: TestClient, store: AppointmentStore
) -> None:
    # 14:30+05:30 == 09:00Z, 15:30+05:30 == 10:00Z
    resp = client.post(
        "/appointments",
        json={
            "provider_id": "provider-tz",
            "start_time": "2026-12-02T14:30:00+05:30",
            "end_time": "2026-12-02T15:30:00+05:30",
        },
    )
    assert resp.status_code == 201
    appt_id = resp.json()["appointment_id"]

    stored = store.get(appt_id)
    assert stored is not None
    assert stored.start_time == datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
    assert stored.end_time == datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
    assert stored.start_time.tzinfo == UTC
    assert stored.end_time.tzinfo == UTC

    # 04:30-05:00 == 09:30Z, 05:30-05:00 == 10:30Z -> overlaps 09:00Z-10:00Z
    conflict = client.post(
        "/appointments",
        json={
            "provider_id": "provider-tz",
            "start_time": "2026-12-02T04:30:00-05:00",
            "end_time": "2026-12-02T05:30:00-05:00",
        },
    )
    assert conflict.status_code == 409
    assert store.count() == 1
