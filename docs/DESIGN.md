# System Design — Appointment Booking & Cancellation Service

## 1. Objective and Scope

This service implements a minimal, thread-safe REST API in Python for booking and cancelling provider appointments in memory. The design prioritizes strict correctness of the booking conflict invariant, clear separation of responsibilities, deterministic validation, and verifiable concurrency behavior over feature breadth.

Out of scope by design: frontends/UIs, external databases, distributed locks, authentication/authorization, notifications, and multi-instance orchestration.

---

## 2. Architecture Overview

The application follows a four-module layered architecture inside `app/`:

```mermaid
flowchart LR
    Client["HTTP Client / Pytest TestClient"] --> API["app/main.py (FastAPI REST Layer)"]
    API --> Models["app/models.py (Pydantic Validation & UTC Normalization)"]
    API --> Service["app/service.py (Business Logic & Overlap Check)"]
    Service --> Store["app/store.py (In-Memory Dict + threading.Lock)"]
```

Requests enter through FastAPI routes (`app/main.py`), pass structural and timestamp validation via Pydantic (`app/models.py`), invoke domain operations on `AppointmentService` (`app/service.py`), and atomically read/mutate the synchronized dictionary inside `AppointmentStore` (`app/store.py`).

---

## 3. Component Responsibilities

| Component | Module | Responsibilities |
|---|---|---|
| API Layer | [main.py](../app/main.py) | FastAPI app factory (`create_app`), endpoint routing, HTTP status codes (`200`, `201`, `404`, `409`, `422`), and mapping domain exceptions to JSON error responses. |
| Domain & Schemas | [models.py](../app/models.py) | `AppointmentStatus` enum, `Appointment` dataclass, `BookingRequest` / `AppointmentResponse` / `ErrorResponse` / `HealthResponse` Pydantic models, ISO 8601 parsing, naive-timestamp rejection, and UTC normalization. |
| Service Layer | [service.py](../app/service.py) | `AppointmentService`, `intervals_overlap`, defensive domain validation, atomic booking/cancellation flows, and domain exceptions (`DomainValidationError`, `BookingConflictError`, `AppointmentNotFoundError`, `AlreadyCancelledError`). |
| Storage Layer | [store.py](../app/store.py) | `AppointmentStore` backed by `dict[str, Appointment]` and a single `threading.Lock`, offering `lock_guard()` for atomic transactions plus thread-safe `get`, `list_all`, `count`, and `reset` helpers. |

---

## 4. Service Boundary

- **Inbound boundary**: HTTP JSON requests validated strictly by `BookingRequest` (`extra="forbid"` rejects unexpected fields).
- **Domain boundary**: `AppointmentService` accepts `provider_id`, `start_time`, and `end_time`, enforces validation again defensively so direct Python callers cannot bypass invariants, and raises typed domain exceptions rather than HTTP exceptions.
- **Storage boundary**: `AppointmentStore` returns defensive copies (`dataclasses.replace`) from public readers and `AppointmentService` returns copies as well, preventing callers outside the lock from observing or mutating live stored records.

---

## 5. API Contract

### `GET /health`
- **200 OK**:
```json
{
  "status": "ok"
}
```

### `POST /appointments`
- **Request Body**:
```json
{
  "provider_id": "provider-001",
  "start_time": "2026-12-02T09:00:00Z",
  "end_time": "2026-12-02T10:00:00Z"
}
```
- **201 Created**:
```json
{
  "appointment_id": "2c8d3b9e-...",
  "provider_id": "provider-001",
  "start_time": "2026-12-02T09:00:00Z",
  "end_time": "2026-12-02T10:00:00Z",
  "status": "ACTIVE",
  "created_at": "2026-12-02T06:36:00Z",
  "cancelled_at": null
}
```
- **409 Conflict**: Returned when an `ACTIVE` appointment for the same `provider_id` overlaps `[start_time, end_time)`. Body: `{"detail": "..."}`.
- **422 Unprocessable Entity**: Returned when `provider_id` is missing/blank, timestamps are missing/malformed/naive, or `end_time <= start_time`.

### `POST /appointments/{appointment_id}/cancel`
- **200 OK**: Returns the updated `AppointmentResponse` with `"status": "CANCELLED"` and non-null `"cancelled_at"` UTC timestamp.
- **404 Not Found**: Returned when `appointment_id` does not exist in memory. Body: `{"detail": "..."}`.
- **409 Conflict**: Returned when the appointment exists but already has status `CANCELLED`. Body: `{"detail": "..."}`.

---

## 6. Appointment Data Model

Stored in `AppointmentStore._appointments` keyed by `appointment_id` (`str`, UUID4):

| Field | Type | Description |
|---|---|---|
| `appointment_id` | `str` | Unique UUIDv4 string generated on booking. |
| `provider_id` | `str` | Trimmed non-empty provider identifier. |
| `start_time` | `datetime` | Interval start normalized to `timezone.utc`. |
| `end_time` | `datetime` | Interval end normalized to `timezone.utc` (`end_time > start_time`). |
| `status` | `AppointmentStatus` | `ACTIVE` or `CANCELLED`. |
| `created_at` | `datetime` | UTC creation timestamp. |
| `cancelled_at` | `datetime \| None` | UTC cancellation timestamp, or `None` while `ACTIVE`. |

---

## 7. Booking Invariant

A provider can never hold two `ACTIVE` appointments whose half-open time intervals `[start_time, end_time)` intersect:

```text
For all active appointments a1, a2 with a1.appointment_id != a2.appointment_id
and a1.provider_id == a2.provider_id:
    NOT (a1.start_time < a2.end_time AND a2.start_time < a1.end_time)
```

---

## 8. Overlap Algorithm

`intervals_overlap(existing_start, existing_end, requested_start, requested_end)` evaluates:

```python
existing_start < requested_end and requested_start < existing_end
```

Properties of this half-open `[start, end)` comparison:
- **Adjacent slots allowed**: If `existing = [09:00, 10:00)` and `requested = [10:00, 11:00)`, `10:00 < 10:00` is `False`, so no conflict is reported.
- **Partial, enclosing, and identical overlaps rejected**: All non-empty intersections satisfy both inequalities and return `True`.
- **Provider isolation**: Only appointments matching `provider_id` are inspected.
- **Cancelled exclusion**: Only appointments with `status == AppointmentStatus.ACTIVE` are inspected.
- **Time complexity**: $O(N)$ over stored appointments per booking request, which is fast and straightforward for an in-memory assessment store.

---

## 9. Cancellation Behavior

`cancel_appointment(appointment_id)` acquires `store.lock_guard()`, looks up the record by ID:
- If absent: raises `AppointmentNotFoundError` (HTTP `404`).
- If already `CANCELLED`: raises `AlreadyCancelledError` (HTTP `409`) without altering `cancelled_at`.
- If `ACTIVE`: transitions `status` to `AppointmentStatus.CANCELLED` and sets `cancelled_at = datetime.now(timezone.utc)`.

Cancelled records remain in `AppointmentStore._appointments` for in-memory auditability and accurate repeated-cancellation responses (`409` instead of `404`), while immediately ceasing to block new bookings for that interval.

---

## 10. Concurrency and Locking Strategy

Both booking and cancellation use the same non-reentrant `threading.Lock` owned by `AppointmentStore` and exposed via `store.lock_guard()`:

```text
Booking critical section:
  acquire lock -> filter ACTIVE appointments for provider_id -> check overlap -> insert appointment -> release lock

Cancellation critical section:
  acquire lock -> lookup appointment_id -> check status -> mark CANCELLED + set cancelled_at -> release lock
```

Because overlap checking and insertion happen inside one unbroken lock acquisition, two concurrent threads requesting overlapping slots for the same provider are strictly serialized: the first thread inserts its appointment before the second thread reads active appointments, guaranteeing that only one succeeds and the second observes the conflict.

---

## 11. Error Handling

- **Validation failures**: Pydantic catches structural, blank-string, malformed/naive timestamp, and non-positive duration errors (`422`). `AppointmentService` also enforces validation defensively (`DomainValidationError` -> `422`). Invalid requests never enter the store mutation path.
- **Domain conflicts**: `BookingConflictError` and `AlreadyCancelledError` map to HTTP `409` with a descriptive `detail` string.
- **Missing resources**: `AppointmentNotFoundError` maps to HTTP `404`.

---

## 12. Design Tradeoffs

| Decision | Chosen Approach | Alternative | Tradeoff |
|---|---|---|---|
| Synchronization | Single shared `threading.Lock` | Per-provider lock table or optimistic CAS | Single lock is simple, deadlock-free, and covers both provider bookings and ID-based cancellations; limits cross-provider parallelism under extreme load. |
| Storage indexing | Single `dict[str, Appointment]` scanned linearly | Secondary `dict[str, list[Appointment]]` or interval tree | Linear scan over one dictionary keeps single source of truth without index synchronization bugs; fine for in-memory assessment scale. |
| Cancellation retention | Soft state transition (`ACTIVE -> CANCELLED`) | Deleting record on cancel | Retains in-memory audit trail and distinguishes missing (`404`) from already-cancelled (`409`), at the cost of unbounded memory growth over very long uptime. |
| Validation placement | Pydantic schemas + defensive service checks | Pydantic-only validation | Slight duplication of helper calls (`validate_provider_id`, `parse_and_normalize_utc`) ensures direct Python callers of `AppointmentService` still obey all invariants. |

---

## 13. Why In-Memory Storage Is Appropriate for This Assessment

The assessment explicitly constrains storage to an in-memory dictionary without external databases. In-memory storage eliminates setup friction, avoids network/SQL failure modes unrelated to the core scheduling invariant, enables deterministic millisecond test isolation via `store.reset()`, and keeps concurrency reasoning focused on atomic check-and-insert semantics.

---

## 14. Limitations of the Selected Approach

- **Single-process lock only**: `threading.Lock` does not coordinate across multiple Uvicorn/Gunicorn worker processes or separate hosts.
- **Volatile state**: All bookings and cancellation records are lost when the process restarts.
- **Linear conflict scan & unbounded growth**: Retaining all active and cancelled records in one dictionary grows memory linearly over uptime and scans $O(N)$ records per booking.
- **No authentication or authorization**: Any caller can book or cancel any appointment ID.

See [LIMITATIONS.md](LIMITATIONS.md) for a fuller breakdown and future production recommendations.
