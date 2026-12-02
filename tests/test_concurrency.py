"""Concurrency tests verifying atomic check-and-insert and cancellation safety."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.models import AppointmentStatus
from app.service import intervals_overlap
from app.store import AppointmentStore


def test_simultaneous_overlapping_bookings_allow_exactly_one(
    client: TestClient, store: AppointmentStore
) -> None:
    num_threads = 20
    barrier = threading.Barrier(num_threads)

    def attempt_book() -> int:
        barrier.wait(timeout=5)
        response = client.post(
            "/appointments",
            json={
                "provider_id": "provider-concurrent",
                "start_time": "2026-12-02T09:00:00Z",
                "end_time": "2026-12-02T10:00:00Z",
            },
        )
        return response.status_code

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        status_codes = list(executor.map(lambda _: attempt_book(), range(num_threads)))

    assert status_codes.count(201) == 1
    assert status_codes.count(409) == num_threads - 1

    stored = store.list_all()
    assert len(stored) == 1
    assert stored[0].provider_id == "provider-concurrent"
    assert stored[0].status == AppointmentStatus.ACTIVE


def test_simultaneous_partially_overlapping_bookings_preserve_invariant(
    client: TestClient, store: AppointmentStore
) -> None:
    intervals = [
        ("2026-12-02T09:00:00Z", "2026-12-02T10:00:00Z"),
        ("2026-12-02T09:30:00Z", "2026-12-02T10:30:00Z"),
        ("2026-12-02T09:15:00Z", "2026-12-02T09:45:00Z"),
        ("2026-12-02T08:45:00Z", "2026-12-02T09:15:00Z"),
        ("2026-12-02T09:45:00Z", "2026-12-02T10:15:00Z"),
    ] * 4
    barrier = threading.Barrier(len(intervals))

    def attempt_book(pair: tuple[str, str]) -> int:
        start_time, end_time = pair
        barrier.wait(timeout=5)
        response = client.post(
            "/appointments",
            json={
                "provider_id": "provider-partial-race",
                "start_time": start_time,
                "end_time": end_time,
            },
        )
        return response.status_code

    with ThreadPoolExecutor(max_workers=len(intervals)) as executor:
        status_codes = list(executor.map(attempt_book, intervals))

    assert all(code in (201, 409) for code in status_codes)
    active = [a for a in store.list_all() if a.status == AppointmentStatus.ACTIVE]
    assert len(active) == status_codes.count(201)
    assert len(active) >= 1

    # Verify pairwise that no two stored active appointments overlap.
    for i, appt_a in enumerate(active):
        for appt_b in active[i + 1 :]:
            assert not intervals_overlap(
                appt_a.start_time,
                appt_a.end_time,
                appt_b.start_time,
                appt_b.end_time,
            )


def test_simultaneous_cancellations_succeed_exactly_once(
    client: TestClient, store: AppointmentStore
) -> None:
    created = client.post(
        "/appointments",
        json={
            "provider_id": "provider-cancel-race",
            "start_time": "2026-12-02T11:00:00Z",
            "end_time": "2026-12-02T12:00:00Z",
        },
    )
    assert created.status_code == 201
    appt_id = created.json()["appointment_id"]

    num_threads = 12
    barrier = threading.Barrier(num_threads)

    def attempt_cancel() -> int:
        barrier.wait(timeout=5)
        return client.post(f"/appointments/{appt_id}/cancel").status_code

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        status_codes = list(
            executor.map(lambda _: attempt_cancel(), range(num_threads))
        )

    assert status_codes.count(200) == 1
    assert status_codes.count(409) == num_threads - 1

    stored = store.get(appt_id)
    assert stored is not None
    assert stored.status == AppointmentStatus.CANCELLED


def test_simultaneous_different_provider_bookings_all_succeed(
    client: TestClient, store: AppointmentStore
) -> None:
    num_providers = 16
    barrier = threading.Barrier(num_providers)

    def book_for_provider(idx: int) -> tuple[int, str]:
        barrier.wait(timeout=5)
        provider_id = f"provider-{idx:03d}"
        response = client.post(
            "/appointments",
            json={
                "provider_id": provider_id,
                "start_time": "2026-12-02T09:00:00Z",
                "end_time": "2026-12-02T10:00:00Z",
            },
        )
        return response.status_code, provider_id

    with ThreadPoolExecutor(max_workers=num_providers) as executor:
        results = list(executor.map(book_for_provider, range(num_providers)))

    assert all(code == 201 for code, _ in results)
    stored = store.list_all()
    assert len(stored) == num_providers
    assert {appt.provider_id for appt in stored} == {p for _, p in results}
    assert all(appt.status == AppointmentStatus.ACTIVE for appt in stored)
