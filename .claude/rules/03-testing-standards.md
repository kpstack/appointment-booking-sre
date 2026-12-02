# 03 — Automated Testing Standards

## Test Organization
- Organize tests under `tests/` by responsibility:
  - `conftest.py`: Clean store reset between tests and FastAPI `TestClient` / app fixtures.
  - `test_booking.py`: Booking success, same-provider conflicts, cross-provider independence, adjacent slots, cancelled slot reuse, UTC normalization.
  - `test_cancellation.py`: Active cancellation, missing ID (404), repeated cancellation (409), state preservation (`CANCELLED` retained).
  - `test_validation.py`: Missing/blank `provider_id`, missing timestamps, invalid format, naive timestamps, `end_time <= start_time`, and verification that invalid calls do not mutate stored state.
  - `test_concurrency.py`: Simultaneous multi-threaded overlapping booking attempts ensuring exactly one succeeds and the rest receive conflict responses.

## Quality Mandates
- Do NOT mock away the store, lock, or conflict-detection logic in core unit/integration/concurrency tests.
- Every test must assert both the API response (status code and payload) AND the underlying stored state when verifying persistence or non-mutation.
- Every test file must run deterministically and leave the in-memory store clean for subsequent tests.
- Never claim tests passed unless `pytest` was actually executed after the latest edit and all tests passed.
