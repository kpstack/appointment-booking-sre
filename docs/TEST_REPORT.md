# Test Report

## 1. Test Environment

- **Operating System**: macOS (`darwin`)
- **Locally Verified Python Versions**:
  - `Python 3.14.0` (primary `.venv`)
  - `Python 3.13.16` (clean verification venv)
  - `Python 3.11.17` (clean verification venv)
- **CI Target**: Python `3.11` on `pull_request` to `main` via `.github/workflows/python-tests.yml` (uploads test and coverage reports as artifacts and publishes a step summary)

## 2. Pinned Dependency Versions (`requirements.txt`)

- `fastapi==0.135.1`
- `starlette==0.50.0`
- `uvicorn==0.34.2`
- `pydantic==2.12.5`
- `httpx==0.28.1`
- `anyio==4.12.1`
- `pytest==8.4.2`
- `pytest-cov==6.1.1`
- `ruff==0.11.12`

## 3. Commands Executed

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -v --cov=app --cov-branch --cov-report=term-missing
```

## 4. Test Execution Summary

| Environment | Collected | Passed | Failed | Skipped | Warnings | Duration |
|---|---|---|---|---|---|---|
| Python 3.14.0 (`.venv`, with branch coverage) | 40 | 40 | 0 | 0 | 0 | 4.84s |
| Python 3.13.16 (clean venv) | 40 | 40 | 0 | 0 | 0 | 1.56s |
| Python 3.11.17 (clean venv) | 40 | 40 | 0 | 0 | 0 | 2.88s |

- **Ruff Lint (`ruff check .`)**: `All checks passed!`
- **Ruff Format (`ruff format --check .`)**: `11 files already formatted`

## 5. Line & Branch Coverage (`Python 3.14.0`)

Measured with `pytest -v --cov=app --cov-branch --cov-report=term-missing`:

| Module | Statements | Missed | Branches | Partial | Coverage | Missing Lines |
|---|---|---|---|---|---|---|
| `app/__init__.py` | 0 | 0 | 0 | 0 | 100% | — |
| `app/main.py` | 35 | 1 | 0 | 0 | 97% | `62` (`DomainValidationError` fallback) |
| `app/models.py` | 79 | 0 | 16 | 0 | 100% | — |
| `app/service.py` | 53 | 0 | 12 | 0 | 100% | — |
| `app/store.py` | 33 | 0 | 0 | 0 | 100% | — |
| **TOTAL** | **200** | **1** | **28** | **0** | **99%** | — |

Line `62` in [app/main.py](../app/main.py) maps `DomainValidationError` to HTTP `422`; in normal HTTP requests `BookingRequest` validates all fields before `AppointmentService.book_appointment()` is invoked, making line 62 a defensive safety net.

## 6. Concurrency Test Results

Executed [tests/test_concurrency.py](../tests/test_concurrency.py) across **10 consecutive runs** (`40/40` passing test executions, 0 failures):

1. `test_simultaneous_overlapping_bookings_allow_exactly_one`: 20 barrier-synchronized threads booking the same provider/interval -> `1 x 201`, `19 x 409`, 1 `ACTIVE` record stored.
2. `test_simultaneous_partially_overlapping_bookings_preserve_invariant`: 20 barrier-synchronized threads across 5 partial-overlap intervals -> only `201`/`409`, matching stored `ACTIVE` count, 0 pairwise overlaps.
3. `test_simultaneous_cancellations_succeed_exactly_once`: 12 barrier-synchronized threads cancelling one ID -> `1 x 200`, `11 x 409`, stored status `CANCELLED`.
4. `test_simultaneous_different_provider_bookings_all_succeed`: 16 barrier-synchronized threads booking overlapping slots across 16 distinct providers -> `16 x 201`, 16 `ACTIVE` records stored.

## 7. Controlled Lock-Bypass Mutation Check

In a disposable copy under `/tmp/mutation-check` (never committed to the repository), `AppointmentStore.lock_guard()` in `app/store.py` was mutated to bypass `with self._lock:` (`yield` without locking) and `pytest tests/test_concurrency.py` was executed:

- **Result**: `test_simultaneous_overlapping_bookings_allow_exactly_one` **immediately failed** (`assert 2 == 1` — 2 concurrent `201 Created` responses succeeded instead of 1) without requiring artificial sleeps.
- **Conclusion**: The concurrency test suite genuinely detects race-condition regressions when synchronization is removed.

## 8. Warnings & Remaining Gaps

- **Warnings**: `0 warnings` across Python 3.11.17, 3.13.16, and 3.14.0 after pinning `fastapi==0.135.1`, `starlette==0.50.0`, `httpx==0.28.1`, and `anyio==4.12.1`.
- **Remaining Gaps**:
  - Python `3.12` is verified via GitHub Actions CI rather than locally.
  - Multi-process and distributed concurrency are out of scope (`threading.Lock` is single-process only).
