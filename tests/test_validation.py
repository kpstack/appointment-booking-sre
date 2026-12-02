"""Tests for request validation and state non-mutation on invalid input."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.service import AppointmentService, DomainValidationError
from app.store import AppointmentStore


@pytest.mark.parametrize(
    "payload",
    [
        # Missing provider_id
        {
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
        # Empty / whitespace provider_id
        {
            "provider_id": "",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
        {
            "provider_id": "   ",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
        # Non-string provider_id
        {
            "provider_id": 12345,
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
        # Blank timestamp string
        {
            "provider_id": "provider-001",
            "start_time": "   ",
            "end_time": "2026-12-02T10:00:00Z",
        },
        # Missing timestamps
        {
            "provider_id": "provider-001",
            "end_time": "2026-12-02T10:00:00Z",
        },
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
        },
        # Invalid timestamp format
        {
            "provider_id": "provider-001",
            "start_time": "not-a-timestamp",
            "end_time": "2026-12-02T10:00:00Z",
        },
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02",
            "end_time": "2026-12-02T10:00:00Z",
        },
        {
            "provider_id": "provider-001",
            "start_time": 1796202000,
            "end_time": "2026-12-02T10:00:00Z",
        },
        # Invalid calendar dates
        {
            "provider_id": "provider-001",
            "start_time": "2026-02-30T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
        {
            "provider_id": "provider-001",
            "start_time": "2026-13-01T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
        },
        # Unexpected extra field (extra="forbid")
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00Z",
            "extra_field": "disallowed",
        },
        # Naive timestamps (no timezone offset)
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00",
            "end_time": "2026-12-02T10:00:00Z",
        },
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T10:00:00",
        },
        # End time before start time
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T10:00:00Z",
            "end_time": "2026-12-02T09:00:00Z",
        },
        # End time equal to start time (zero duration)
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T09:00:00Z",
        },
        # Same instant across different offsets (zero duration)
        {
            "provider_id": "provider-001",
            "start_time": "2026-12-02T09:00:00Z",
            "end_time": "2026-12-02T14:30:00+05:30",
        },
    ],
)
def test_invalid_booking_payload_rejected_without_mutating_store(
    client: TestClient,
    store: AppointmentStore,
    payload: dict[str, Any],
) -> None:
    seed = client.post(
        "/appointments",
        json={
            "provider_id": "provider-seed",
            "start_time": "2026-12-02T12:00:00Z",
            "end_time": "2026-12-02T13:00:00Z",
        },
    )
    assert seed.status_code == 201
    snapshot_before = store.list_all()

    response = client.post("/appointments", json=payload)
    assert response.status_code == 422
    assert store.list_all() == snapshot_before


def test_service_layer_rejects_naive_datetime_directly(
    service: AppointmentService, store: AppointmentStore
) -> None:
    naive_start = datetime(2026, 12, 2, 9, 0)
    aware_end = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)

    with pytest.raises(DomainValidationError):
        service.book_appointment("provider-001", naive_start, aware_end)

    assert store.count() == 0


def test_service_layer_rejects_non_positive_duration_and_blank_provider(
    service: AppointmentService, store: AppointmentStore
) -> None:
    start = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
    end = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)

    with pytest.raises(DomainValidationError):
        service.book_appointment("provider-001", start, end)

    with pytest.raises(DomainValidationError):
        service.book_appointment("   ", end, start)

    assert store.count() == 0
