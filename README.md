# Appointment Booking & Cancellation Service

[![Python Tests & Lint](https://github.com/kpstack/appointment-booking-sre-assessment/actions/workflows/python-tests.yml/badge.svg)](https://github.com/kpstack/appointment-booking-sre-assessment/actions/workflows/python-tests.yml)

A minimal, thread-safe Python REST service for booking and cancelling provider appointments in memory without overlapping active intervals.

## 1. Assessment Scope

**In Scope:**
- `POST /appointments` to book a valid provider and positive-duration UTC-normalized interval.
- `POST /appointments/{appointment_id}/cancel` to cancel an existing active appointment while retaining its cancelled record in memory.
- `GET /health` minimal health endpoint.
- Atomic check-and-insert and synchronized cancellation using `threading.Lock` over an in-memory dictionary.
- Automated `pytest` + `httpx` tests (unit, validation, boundary, non-mutation, and multi-threaded concurrency), Ruff lint/format checks, branch coverage reporting, and GitHub Actions CI.

**Out of Scope (Prohibited by Assessment Constraints):**
- Frontend/UI code (React, Angular, Vue, JS/TS, HTML/CSS).
- External databases or caches (PostgreSQL, MySQL, Redis, MongoDB).
- Containers, orchestration, cloud IaC, authentication, notifications, or calendar integrations.

## 2. Key Capabilities

- Enforces single-provider non-overlapping active intervals using half-open `[start_time, end_time)` semantics.
- Permits back-to-back (adjacent) appointments and concurrent independent providers.
- Rejects missing/blank identifiers, malformed/date-only/numeric/naive timestamps, non-positive durations, and unexpected request fields without mutating stored bookings.
- Normalizes all timezone-aware ISO 8601 inputs to UTC before storage and comparison.
- Retains cancelled bookings with `CANCELLED` status so slot reuse succeeds and repeated cancellations return `409 Conflict`.

## 3. Technology Stack

- **Language**: Python 3.11+ (verified locally on `3.11.17`, `3.13.16`, `3.14.0`; CI matrix covers `3.11`–`3.14`)
- **API & Validation**: FastAPI (`0.135.1`), Starlette (`0.50.0`), Pydantic (`2.12.5`), Uvicorn (`0.34.2`)
- **Synchronization & Storage**: Python standard library `threading.Lock` + in-memory `dict`
- **Quality & Testing**: Pytest (`8.4.2`), HTTPX (`0.28.1`), pytest-cov (`6.1.1`), Ruff (`0.11.12`)

## 4. Architecture Overview

The application separates HTTP transport, schema validation, domain logic, and synchronized storage across four modules under `app/`:

- [app/main.py](app/main.py): FastAPI `create_app` factory, REST endpoints, and exception-to-HTTP mapping.
- [app/models.py](app/models.py): `AppointmentStatus`, `Appointment` dataclass, Pydantic request/response schemas, `validate_provider_id`, and `parse_and_normalize_utc`.
- [app/service.py](app/service.py): `AppointmentService`, `intervals_overlap`, defensive domain checks, and typed domain exceptions.
- [app/store.py](app/store.py): `AppointmentStore` with shared `threading.Lock`, `lock_guard()`, defensive-copy readers, and `reset()`.

## 5. Architecture Diagram

```mermaid
flowchart LR
    Client["HTTP Client / Pytest TestClient"] --> API["app/main.py (FastAPI REST Layer)"]
    API --> Models["app/models.py (Pydantic Validation & UTC Normalization)"]
    API --> Service["app/service.py (Business Logic & Overlap Check)"]
    Service --> Store["app/store.py (In-Memory Dict + threading.Lock)"]
```

## 6. Booking Invariant

A provider can never hold two `ACTIVE` appointments whose half-open intervals `[start_time, end_time)` overlap:

```python
existing.start_time < requested.end_time and requested.start_time < existing.end_time
```

- Adjacent intervals (`existing.end_time == requested.start_time`) evaluate to `False` and are **accepted**.
- Different `provider_id` values never conflict.
- `CANCELLED` appointments are excluded from overlap checks.
- Conflict checks and insertion run atomically inside `store.lock_guard()`.

## 7. API Endpoints & Examples

| Method | Path | Success | Error Responses |
|---|---|---|---|
| `GET` | `/health` | `200 OK` | — |
| `POST` | `/appointments` | `201 Created` | `409 Conflict` (overlap), `422 Unprocessable Entity` (validation) |
| `POST` | `/appointments/{appointment_id}/cancel` | `200 OK` | `404 Not Found` (missing), `409 Conflict` (already cancelled) |

### Health Check

```bash
curl -s http://127.0.0.1:8000/health
```

```json
{"status":"ok"}
```

### Example Successful Booking (`201 Created`)

```bash
curl -i -X POST http://127.0.0.1:8000/appointments \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": "provider-001",
    "start_time": "2026-12-02T09:00:00Z",
    "end_time": "2026-12-02T10:00:00Z"
  }'
```

```json
{
  "appointment_id": "0aa758cf-7dd7-438f-97bf-8ef177e69c46",
  "provider_id": "provider-001",
  "start_time": "2026-12-02T09:00:00Z",
  "end_time": "2026-12-02T10:00:00Z",
  "status": "ACTIVE",
  "created_at": "2026-12-02T06:42:40.804732Z",
  "cancelled_at": null
}
```

### Example Rejected Overlapping Booking (`409 Conflict`)

```bash
curl -i -X POST http://127.0.0.1:8000/appointments \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": "provider-001",
    "start_time": "2026-12-02T09:30:00Z",
    "end_time": "2026-12-02T10:30:00Z"
  }'
```

```json
{
  "detail": "Provider 'provider-001' already has an active overlapping appointment (0aa758cf-7dd7-438f-97bf-8ef177e69c46)"
}
```

### Example Cancellation (`200 OK`)

```bash
curl -i -X POST http://127.0.0.1:8000/appointments/0aa758cf-7dd7-438f-97bf-8ef177e69c46/cancel
```

```json
{
  "appointment_id": "0aa758cf-7dd7-438f-97bf-8ef177e69c46",
  "provider_id": "provider-001",
  "start_time": "2026-12-02T09:00:00Z",
  "end_time": "2026-12-02T10:00:00Z",
  "status": "CANCELLED",
  "created_at": "2026-12-02T06:42:40.804732Z",
  "cancelled_at": "2026-12-02T06:42:40.956402Z"
}
```

## 8. Setup Instructions

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 9. Execution Instructions

Run with a **single worker** process so `threading.Lock` synchronizes all requests against the shared in-memory store:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 10. Test & Quality Verification Instructions

```bash
ruff check .
ruff format --check .
pytest -v --cov=app --cov-branch --cov-report=term-missing
```

## 11. Actual Test Results

- **Lint & Format**: `ruff check .` (`All checks passed!`), `ruff format --check .` (`11 files already formatted`).
- **Automated Tests**: `40 passed, 0 failed, 0 warnings` across clean virtual environments on Python `3.14.0` (`4.84s`), `3.13.16` (`1.56s`), and `3.11.17` (`2.88s`).
- **Branch Coverage (`app/`)**: **99%** total (`200` statements, `1` missed defensive fallback at `app/main.py:62`; `28` branches, `0` partial/missed branches).
- **Concurrency & Mutation Verification**: `tests/test_concurrency.py` passed `10/10` consecutive runs (`40/40`); bypassing `self._lock` in a disposable `/tmp` copy caused `test_simultaneous_overlapping_bookings_allow_exactly_one` to fail immediately (`2 == 1`).

See [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for full details.

## 12. Documentation Links

- [docs/DESIGN.md](docs/DESIGN.md) — Architecture, data model, overlap invariant, locking scope, and tradeoffs.
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) — Explicit timezone, interval, lifecycle, and error-status assumptions.
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md) — In-memory and single-process limitations plus production recommendations.
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) — Verified environment, coverage, concurrency, and mutation test results.
- [docs/AI_USAGE.md](docs/AI_USAGE.md) — Transparent log of AI prompts, edits, and independent verification.
- [docs/FINAL_AUDIT.md](docs/FINAL_AUDIT.md) — Independent source code audit and remediation log.
- [docs/REQUIREMENT_TRACEABILITY.md](docs/REQUIREMENT_TRACEABILITY.md) — Requirement-to-code-to-test traceability matrix.

## 13. Assumptions & Limitations Summary

- **Assumptions**: ISO 8601 timezone-aware timestamps required (naive timestamps, date-only strings, and numeric epochs rejected), non-UTC offsets normalized to UTC, half-open `[start, end)` intervals with `end > start`, soft-cancel state retained in memory, and single-process `threading.Lock`.
- **Limitations**: All bookings are lost on restart; `threading.Lock` does not coordinate across multiple worker processes (`--workers > 1`) or hosts; linear `O(N)` conflict scan; no authentication or persistent audit store.
