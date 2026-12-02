"""FastAPI application entry point and REST endpoint definitions."""

from __future__ import annotations

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse

from app.models import (
    AppointmentResponse,
    BookingRequest,
    ErrorResponse,
    HealthResponse,
)
from app.service import (
    AlreadyCancelledError,
    AppointmentNotFoundError,
    AppointmentService,
    BookingConflictError,
    DomainValidationError,
)
from app.store import AppointmentStore


def create_app(store: AppointmentStore | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app_store = store if store is not None else AppointmentStore()
    service = AppointmentService(app_store)

    application = FastAPI(
        title="Appointment Booking & Cancellation Service",
        version="1.0.0",
        description="Thread-safe in-memory appointment booking and cancellation API.",
    )
    application.state.store = app_store
    application.state.service = service

    @application.get(
        "/health",
        response_model=HealthResponse,
        status_code=status.HTTP_200_OK,
    )
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.post(
        "/appointments",
        response_model=AppointmentResponse,
        status_code=status.HTTP_201_CREATED,
        responses={
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def book_appointment(payload: BookingRequest) -> AppointmentResponse | JSONResponse:
        try:
            appointment = service.book_appointment(
                provider_id=payload.provider_id,
                start_time=payload.start_time,
                end_time=payload.end_time,
            )
        except DomainValidationError as exc:
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                content=ErrorResponse(detail=str(exc)).model_dump(),
            )
        except BookingConflictError as exc:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=ErrorResponse(detail=str(exc)).model_dump(),
            )
        return AppointmentResponse.from_domain(appointment)

    @application.post(
        "/appointments/{appointment_id}/cancel",
        response_model=AppointmentResponse,
        status_code=status.HTTP_200_OK,
        responses={
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
        },
    )
    def cancel_appointment(appointment_id: str) -> AppointmentResponse | JSONResponse:
        try:
            appointment = service.cancel_appointment(appointment_id)
        except AppointmentNotFoundError as exc:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=ErrorResponse(detail=str(exc)).model_dump(),
            )
        except AlreadyCancelledError as exc:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=ErrorResponse(detail=str(exc)).model_dump(),
            )
        return AppointmentResponse.from_domain(appointment)

    return application


app = create_app()
