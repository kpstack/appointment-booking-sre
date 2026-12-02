# 02 — Booking Conflict Invariant & Concurrency

## Core Invariant
A provider MUST NEVER have two overlapping `ACTIVE` appointments at any point in time.

## Exact Overlap Formula
Given an existing appointment `existing` and a requested interval `requested` for the same `provider_id`:
```python
existing.start_time < requested.end_time and requested.start_time < existing.end_time
```
- **Half-open semantics `[start_time, end_time)`**:
  - Adjacent (back-to-back) appointments where `existing.end_time == requested.start_time` or `requested.end_time == existing.start_time` do NOT overlap and MUST be accepted.
  - Equal intervals or partial intersections MUST be rejected.

## Filtering Rules
- Compare only against appointments belonging to the same `provider_id`. Different providers never conflict.
- Exclude appointments whose status is `CANCELLED`. Cancelled appointments remain in storage for in-memory auditability but do not block availability.

## Timestamp Normalization & Validation
- Reject missing, empty, or whitespace-only `provider_id`.
- Reject malformed timestamps and naive timestamps (missing `tzinfo` / UTC offset).
- Normalize all timezone-aware timestamps to UTC (`datetime.timezone.utc`) before storage and overlap comparisons.
- Require `end_time > start_time` (strictly positive duration).

## Atomicity Requirement
- Conflict checking and insertion MUST execute inside a single critical section protected by a shared `threading.Lock`:
  1. Acquire lock.
  2. Scan active appointments for `provider_id`.
  3. Reject on overlap without mutating storage.
  4. Insert new appointment if no conflict exists.
  5. Release lock.
- Cancellation state transitions MUST acquire the same `threading.Lock` before reading/updating appointment status.
- Never perform overlap checks outside the lock.
