# Final Independent Engineering Audit

## Scope & Methodology

Independent review of the `appointment-booking/` codebase covering:
- Root project governance files present during the initial audit (subsequently removed in the Antigravity submission cleanup while preserving all code, tests, CI, and documentation)
- `app/models.py`, `app/store.py`, `app/service.py`, `app/main.py`
- `tests/conftest.py`, `tests/test_booking.py`, `tests/test_cancellation.py`, `tests/test_validation.py`, `tests/test_concurrency.py`
- `requirements.txt`, `README.md`, and `docs/*.md`
- Git repository status, local Python runtimes (`3.11.17`, `3.13.16`, `3.14.0`), and GitHub CLI authentication state.

## Summary Verdict

The core architecture, booking overlap invariant (`existing.start_time < requested.end_time and requested.start_time < existing.end_time`), UTC normalization, naive-timestamp rejection, and single-process `threading.Lock` atomicity are fundamentally sound. **No Critical or High security/correctness defects** were found in the core booking or cancellation logic. Three **Medium** release/quality gaps and four **Low** hardening items were identified and scheduled for resolution prior to public release.

---

## Audit Findings

### Critical
*None identified.*

### High
*None identified.*

---

### Medium

#### M-01: Unpinned Dependencies & `StarletteDeprecationWarning` on `TestClient`
- **Location**: [requirements.txt](../requirements.txt)
- **Observation**: Wide upper bounds (`fastapi>=0.115.0,<1.0.0`, `httpx>=0.27.0,<1.0.0`) resolved `fastapi==0.165.0` with `starlette==1.10.0` and `httpx==0.29.0`, producing `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` during test runs.
- **Impact**: Non-reproducible builds across environments and noisy deprecation warnings during CI/test runs.
- **Remediation**: Select and pin a verified compatible combination of `fastapi`, `uvicorn`, `pydantic`, `httpx`, `pytest`, `pytest-cov`, and `ruff` that works cleanly across Python 3.11–3.14 with zero deprecation warnings, and verify installation from clean virtual environments.

#### M-02: Incomplete Concurrency & Edge-Case Test Coverage
- **Location**: [tests/test_concurrency.py](../tests/test_concurrency.py), [tests/test_validation.py](../tests/test_validation.py)
- **Observation**:
  1. `test_concurrency.py` lacked an explicit multi-threaded test verifying simultaneous bookings across **different providers** all succeed without false contention.
  2. `test_validation.py` lacked explicit cases for invalid calendar dates (e.g., `2026-02-30T09:00:00Z`) and rejected extra JSON fields (`extra="forbid"`).
  3. No `pytest-cov` line/branch coverage report or controlled lock-bypass mutation check had been executed yet.
- **Remediation**: Add missing test cases, run `pytest --cov=app --cov-branch`, and run a disposable lock-bypass mutation check to prove concurrency tests fail without synchronization.

#### M-03: Missing Release, Hygiene, CI, and Traceability Artifacts
- **Location**: Project root, `.github/workflows/`, `docs/`
- **Observation**: `.gitignore`, Ruff configuration/lint checks, `.github/workflows/python-tests.yml` (Python 3.11–3.14 matrix), and `docs/REQUIREMENT_TRACEABILITY.md` were missing, and `appointment-booking/` was not yet initialized as a clean Git repository.
- **Remediation**: Add `.gitignore`, Ruff configuration in `pyproject.toml`, GitHub Actions workflow, and `docs/REQUIREMENT_TRACEABILITY.md`, then verify locally and via GitHub Actions after publishing.

---

### Low

#### L-01: `iter_active_for_provider_unlocked` Returns Live Store References
- **Location**: [app/store.py](../app/store.py)
- **Observation**: Public accessors (`get`, `list_all`) return defensive copies via `dataclasses.replace()`, whereas `iter_active_for_provider_unlocked` returns references to stored `Appointment` objects. Although `AppointmentService` only reads fields while holding `lock_guard()`, returning defensive copies prevents accidental future mutation even inside service code.
- **Remediation**: Return `[replace(appt) ...]` in `iter_active_for_provider_unlocked`.

#### L-02: Import-Time `logging.basicConfig()` Side Effect
- **Location**: [app/main.py](../app/main.py)
- **Observation**: Calling `logging.basicConfig(...)` at module import time configures the global root logger whenever `app.main` is imported by tests or ASGI servers.
- **Remediation**: Remove import-time `logging.basicConfig(...)` from `app/main.py` (letting Uvicorn or explicit entrypoints configure root logging while keeping module loggers via `logging.getLogger(__name__)`).

#### L-03: `TestClient` Concurrency vs. Service-Level Threading Coverage
- **Location**: [tests/test_concurrency.py](../tests/test_concurrency.py)
- **Observation**: Concurrency tests exercise `TestClient` across threads; verifying repeated iterations (e.g. multiple rounds) increases confidence against scheduler timing luck.
- **Remediation**: Add a multi-round stress check / repeated execution and verify stored state invariants on every iteration.

#### L-04: Consistent `422` Error Structure Documentation
- **Location**: [docs/ASSUMPTIONS.md](ASSUMPTIONS.md)
- **Observation**: Domain errors (`404`, `409`, `DomainValidationError` `422`) return `{"detail": "..."}` whereas FastAPI's `RequestValidationError` returns `{"detail": [...]}`. Both are standard FastAPI behavior, and documenting this distinction in `ASSUMPTIONS.md` removes ambiguity for API consumers.
- **Remediation**: Document error response shapes explicitly in `docs/ASSUMPTIONS.md` and `docs/DESIGN.md`.
