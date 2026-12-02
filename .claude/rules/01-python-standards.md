# 01 — Python Engineering Standards

## Language & Runtime
- Target Python 3.11+ exclusively for application and test code.
- Use standard library facilities (`threading.Lock`, `datetime`, `timezone`, `uuid`, `enum`, `dataclasses`, `logging`) wherever sufficient.

## Architecture & Modularity
- Maintain strict separation of concerns across `app/`:
  - `models.py`: Pydantic request/response schemas, internal domain models/enums, and input validation.
  - `store.py`: Thread-safe in-memory dictionary store and reset/inspection helpers for tests.
  - `service.py`: Business logic (booking, overlap detection, cancellation) and domain exceptions.
  - `main.py`: FastAPI initialization, route wiring, HTTP status codes, and exception-to-response mapping.
- Never place business rules, conflict detection, or direct storage manipulation in `main.py`.

## Code Quality
- Provide complete Python type annotations on all functions, methods, and attributes.
- Use clear, domain-accurate names (`provider_id`, `appointment_id`, `start_time`, `end_time`, `status`).
- Define explicit domain exceptions (e.g., `BookingConflictError`, `AppointmentNotFoundError`, `AlreadyCancelledError`) rather than raising HTTP exceptions inside the service layer.
- Avoid over-engineering: no repository interfaces, dependency injection frameworks, ORMs, or premature abstractions.
- Log meaningful lifecycle and error events using standard Python `logging` without leaking sensitive data.
