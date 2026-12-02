# AI Usage Transparency Log

This document records the actual AI-assisted engineering interactions conducted during this assessment project, including design choices, modifications made during implementation, and independent verification performed.

## Session Context

- **Assistant**: Gemini 4 Hydrogen (via Antigravity CLI)
- **Workspace**: `appointment-booking/`
- **Nature of Interaction**: End-to-end engineering task initiated from the user's assessment specification prompt, decomposed into architecture design, core implementation, automated test creation, live server verification, and documentation.

---

## Interaction Records

### AI-001 — Architecture & Layered Module Design
- **Purpose**: Establish clean module boundaries separating HTTP transport, validation, business logic, and synchronized storage.
- **Actual Prompt (Summary)**: User assessment specification (`# 4. APPLICATION ARCHITECTURE`) requiring `models.py`, `store.py`, `service.py`, and `main.py` with no frontend, no external database, and no business logic in `main.py`.
- **AI Response Summary**: Proposed a four-module architecture: `models.py` (Pydantic schemas + `Appointment` dataclass + validation helpers), `store.py` (`AppointmentStore` with `threading.Lock` and `lock_guard()`), `service.py` (`AppointmentService` with typed domain exceptions), and `main.py` (`create_app(store)` factory + HTTP mapping).
- **Decision**: `EDITED`
- **Reason for Decision**: Initially considered storing/returning raw mutable `Appointment` references from the store, then refined the design to return defensive copies (`dataclasses.replace(...)`) from `store.get()`, `store.list_all()`, `book_appointment()`, and `cancel_appointment()` so external callers cannot mutate stored records outside `threading.Lock`. Also added a `create_app(store=None)` factory alongside module-level `app` for clean test isolation.
- **Files / Decisions Affected**: [app/models.py](../app/models.py), [app/store.py](../app/store.py), [app/service.py](../app/service.py), [app/main.py](../app/main.py).
- **Independent Verification**: Verified app instantiation and route behavior via `pytest` (`TestClient`) and live `uvicorn app.main:app` HTTP requests.

### AI-002 — Booking Conflict Invariant & Timestamp Normalization
- **Purpose**: Implement the exact half-open interval overlap check and strict UTC timestamp validation.
- **Actual Prompt (Summary)**: Assessment sections `# 5. BOOKING FUNCTIONALITY` and `# 6. BOOKING CONFLICT INVARIANT` specifying `existing.start_time < requested.end_time AND requested.start_time < existing.end_time`, rejection of naive timestamps, and UTC normalization.
- **AI Response Summary**: Generated `intervals_overlap()` using the exact half-open formula and `parse_and_normalize_utc()` using `datetime.fromisoformat()`.
- **Decision**: `EDITED`
- **Reason for Decision**: Pydantic v2's default `datetime` parser accepts integers/floats as Unix epochs and Python 3.11+ `datetime.fromisoformat()` accepts date-only strings like `"2026-12-02"` as naive midnight datetimes. Added explicit type/format guards in `parse_and_normalize_utc()` to reject booleans, numbers, blank strings, and date-only strings before checking `tzinfo` and normalizing to `timezone.utc`. Also duplicated validation defensively in `AppointmentService.book_appointment()` so direct Python service callers cannot bypass Pydantic checks.
- **Files / Decisions Affected**: [app/models.py](../app/models.py), [app/service.py](../app/service.py).
- **Independent Verification**: Verified with parametrized boundary/negative tests in [tests/test_booking.py](../tests/test_booking.py) and [tests/test_validation.py](../tests/test_validation.py) (all 25 booking/validation cases passed).

### AI-003 — Concurrency & Thread-Safety Design
- **Purpose**: Guarantee atomic check-and-insert during booking and thread-safe state transition during cancellation.
- **Actual Prompt (Summary)**: Assessment sections `# 7. CONCURRENCY AND THREAD SAFETY` and `# 8. CANCELLATION FUNCTIONALITY` requiring `threading.Lock` around the complete check-and-insert sequence and cancellation state update.
- **AI Response Summary**: Designed `AppointmentStore` with a single `threading.Lock`, a `lock_guard()` context manager, and `*_unlocked` internal helpers consumed only inside `service.py` critical sections.
- **Decision**: `ACCEPTED`
- **Reason for Decision**: Using a single non-reentrant `threading.Lock` with explicit `_unlocked` naming clearly distinguishes lock-internal primitives from lock-acquiring public helpers (`get`, `list_all`, `count`, `reset`), preventing deadlocks and check-then-act races.
- **Files / Decisions Affected**: [app/store.py](../app/store.py), [app/service.py](../app/service.py).
- **Independent Verification**: Verified via multi-threaded `ThreadPoolExecutor` + `threading.Barrier` tests in [tests/test_concurrency.py](../tests/test_concurrency.py) (20-thread identical overlap, 20-thread partial overlap, and 12-thread duplicate cancellation all passed).

### AI-004 — Automated Test Suite Generation
- **Purpose**: Cover all 16 mandatory acceptance criteria, negative/boundary cases, store non-mutation checks, and concurrency tests without mocking core logic.
- **Actual Prompt (Summary)**: Assessment section `# 10. AUTOMATED TESTING` requiring focused tests under `tests/` verifying both HTTP responses and underlying store state.
- **AI Response Summary**: Authored `conftest.py`, `test_booking.py`, `test_cancellation.py`, `test_validation.py`, and `test_concurrency.py` (32 total collected test cases).
- **Decision**: `EDITED`
- **Reason for Decision**: Expanded beyond identical-interval concurrency to include a 20-thread partially-overlapping interval race test and a 12-thread concurrent cancellation test, and added store snapshot assertions (`store.list_all() == snapshot_before`) on every validation failure and conflict case.
- **Files / Decisions Affected**: [tests/conftest.py](../tests/conftest.py), [tests/test_booking.py](../tests/test_booking.py), [tests/test_cancellation.py](../tests/test_cancellation.py), [tests/test_validation.py](../tests/test_validation.py), [tests/test_concurrency.py](../tests/test_concurrency.py).
- **Independent Verification**: Executed `.venv/bin/pytest -v`; observed `32 passed, 1 warning in 1.90s`.

### AI-005 — Documentation & Verification Discipline
- **Purpose**: Produce synchronized, honest documentation (`README.md`, `DESIGN.md`, `ASSUMPTIONS.md`, `TEST_REPORT.md`, `LIMITATIONS.md`, `AI_USAGE.md`) and `.claude/rules/`.
- **Actual Prompt (Summary)**: Assessment sections `# 3`, `# 11`–`# 16` requiring rules, design docs with Mermaid diagram, assumptions, limitations, test report, AI log, and verified README examples.
- **AI Response Summary**: Drafted all documentation and executed a live `uvicorn` HTTP smoke script to verify actual API payloads, status codes, and startup commands before finalizing `README.md` and `docs/TEST_REPORT.md`.
- **Decision**: `EDITED`
- **Reason for Decision**: First live Uvicorn check inside the sandbox failed on TCP bind/connect (`Operation not permitted` due to sandbox network restriction); re-ran the identical live server verification outside the sandbox to verify actual Uvicorn HTTP responses rather than extrapolating from `TestClient` alone. Explicitly documented the absence of a standalone PDF file in `ASSUMPTIONS.md` and the absence of a `pytest-cov` run in the initial `TEST_REPORT.md`.
- **Files / Decisions Affected**: [README.md](../README.md), [docs/DESIGN.md](DESIGN.md), [docs/ASSUMPTIONS.md](ASSUMPTIONS.md), [docs/TEST_REPORT.md](TEST_REPORT.md), [docs/LIMITATIONS.md](LIMITATIONS.md), [docs/AI_USAGE.md](AI_USAGE.md).
- **Independent Verification**: Re-ran `.venv/bin/pytest -v` (`32 passed` at that stage) and verified live Uvicorn responses.

### AI-006 — Independent Source Audit, Dependency Pinning & Quality Hardening
- **Purpose**: Conduct a skeptical audit of the initial implementation, resolve deprecation warnings, add Ruff + `pytest-cov` + multi-Python verification, add missing concurrency/validation edge cases, and prepare CI/GitHub release artifacts.
- **Actual Prompt (Summary)**: Follow-up "FINAL MISSION: APPOINTMENT BOOKING — ENGINEERING AUDIT, RELEASE HARDENING & PUBLIC GITHUB SUBMISSION" instructing independent audit (`docs/FINAL_AUDIT.md`), dependency pinning to eliminate `StarletteDeprecationWarning`, Ruff checks, `pytest-cov` branch coverage, lock-bypass mutation testing, GitHub Actions CI (`.github/workflows/python-tests.yml`), traceability matrix (`docs/REQUIREMENT_TRACEABILITY.md`), and public GitHub repository publication (`appointment-booking-sre-assessment`).
- **AI Response Summary**: Produced `docs/FINAL_AUDIT.md`, updated `app/store.py` (`iter_active_for_provider_unlocked` defensive copies), cleaned up import-time `logging.basicConfig()` in `app/main.py`, added `pyproject.toml`, `.gitignore`, `.github/workflows/python-tests.yml`, and `docs/REQUIREMENT_TRACEABILITY.md`, expanded tests to 40 cases, and pinned `fastapi==0.135.1`, `starlette==0.50.0`, `httpx==0.28.1`, `anyio==4.12.1`, `uvicorn==0.34.2`, `pydantic==2.12.5`, `pytest==8.4.2`, `pytest-cov==6.1.1`, `ruff==0.11.12`.
- **Decision**: `EDITED`
- **Reason for Decision**: First pinning attempt (`fastapi==0.128.0` + `anyio==4.16.0`) removed the `httpx` warning but surfaced an `anyio.abc.BlockingPortal` deprecation warning in Starlette `TestClient`; verified `fastapi==0.135.1` + `starlette==0.50.0` + `anyio==4.12.1` + `httpx==0.28.1` achieves zero warnings across clean virtual environments on Python 3.11, 3.13, and 3.14. Also fixed Ruff `UP017`, `UP038`, `I001`, and `E501` findings without altering core business logic.
- **Files / Decisions Affected**: [requirements.txt](../requirements.txt), [pyproject.toml](../pyproject.toml), [.gitignore](../.gitignore), [app/store.py](../app/store.py), [app/main.py](../app/main.py), [tests/test_validation.py](../tests/test_validation.py), [tests/test_cancellation.py](../tests/test_cancellation.py), [tests/test_concurrency.py](../tests/test_concurrency.py), [.github/workflows/python-tests.yml](../.github/workflows/python-tests.yml), [docs/FINAL_AUDIT.md](FINAL_AUDIT.md), [docs/REQUIREMENT_TRACEABILITY.md](REQUIREMENT_TRACEABILITY.md).
- **Independent Verification**: Executed Ruff (`All checks passed!`, `11 files already formatted`), ran 40-test suite across clean Python `3.11.17`, `3.13.16`, and `3.14.0` venvs (0 warnings, `99%` line+branch coverage), ran 10x repeated concurrency runs (`40/40` passed), and executed a disposable `/tmp` lock-bypass mutation check confirming `test_simultaneous_overlapping_bookings_allow_exactly_one` fails (`2 == 1`) when the lock is bypassed.

### AI-007 — Antigravity Submission Cleanup & Main Branch Protection
- **Purpose**: Remove Claude-specific rule files (`.claude/` and `CLAUDE.md`) for the Antigravity submission while preserving all application code, tests, CI, and assessment docs, and enforce `main` branch protection on GitHub.
- **Actual Prompt (Summary)**: User requested removing `.claude/` and root `CLAUDE.md`, preserving deliverables, updating doc references if necessary, configuring `main` branch protection (PR required, required CI checks, no force push/deletion, no admin bypass, 0 required reviewer approvals), and verifying direct push blocking, PR/CI flow, public visibility, and tests.
- **AI Response Summary**: Enabled `main` branch protection via GitHub API (`enforce_admins: true`, `required_approving_review_count: 0`, strict required checks `Python 3.11`–`Python 3.14`, `allow_force_pushes: false`, `allow_deletions: false`), removed `.claude/` and `CLAUDE.md`, verified direct push rejection on `main`, and merged cleanup via Pull Request after CI passed.
- **Decision**: `ACCEPTED`
- **Reason for Decision**: Keeping only Antigravity-relevant repository artifacts and protecting `main` with automated CI gates strengthens submission hygiene and merge safety without altering application logic.
- **Files / Decisions Affected**: Removed `.claude/` and `CLAUDE.md`; updated [FINAL_AUDIT.md](FINAL_AUDIT.md) and [AI_USAGE.md](AI_USAGE.md); enabled GitHub branch protection on `main`.
- **Independent Verification**: Confirmed direct push to `main` rejected by GitHub hook, confirmed PR CI matrix (`Python 3.11`–`3.14`) passed and merged, confirmed public repo state, and ran full local `ruff` + `pytest` suite.

## Role Distinction

All code, tests, audit documentation, and release scripts were authored and executed by the AI engineering assistant under the candidate's explicit specifications and authorization (`appointment-booking-sre-assessment` repository creation). Candidate review is noted as the final human sign-off step after repository publication.
