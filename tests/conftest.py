"""Shared pytest fixtures providing isolated store and FastAPI TestClient."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.service import AppointmentService
from app.store import AppointmentStore


@pytest.fixture
def store() -> AppointmentStore:
    """Provide a fresh in-memory store for each test."""
    return AppointmentStore()


@pytest.fixture
def service(store: AppointmentStore) -> AppointmentService:
    """Provide a service instance bound to the isolated test store."""
    return AppointmentService(store)


@pytest.fixture
def client(store: AppointmentStore) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient wired to the isolated test store."""
    test_app = create_app(store=store)
    with TestClient(test_app) as test_client:
        yield test_client
    store.reset()
