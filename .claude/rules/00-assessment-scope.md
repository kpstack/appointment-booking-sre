# 00 — Assessment Scope & Boundaries

## Purpose
Keep the project strictly scoped to the assessment specification. Simplicity, correctness, and verifiability take priority over feature breadth.

## Hard Boundaries
- **In-Scope**:
  - `POST /appointments` to book an appointment for a provider in a UTC-normalized half-open interval `[start_time, end_time)`.
  - `POST /appointments/{appointment_id}/cancel` to cancel an existing active appointment.
  - `GET /health` minimal health-check endpoint.
  - In-memory dictionary storage protected by `threading.Lock`.
  - Focused `pytest` + `httpx` test suite and required assessment documentation.
- **Explicitly Out-of-Scope (Forbidden)**:
  - Frontend code or assets (React, Angular, Vue, HTML, CSS, JS/TS).
  - External databases or caches (PostgreSQL, MySQL, SQLite, Redis, MongoDB).
  - Containerization, orchestration, or IaC (Docker, Kubernetes, Terraform).
  - Authentication, authorization, RBAC, user accounts, notifications, emails, or calendar integrations.
  - Unrequested endpoints (e.g., listing/searching/rescheduling/deleting appointments) unless explicitly required.

## Change Control
- Any ambiguity must be resolved by documenting an explicit assumption in `docs/ASSUMPTIONS.md` before implementation.
- Do not add runtime packages outside the approved stack (`fastapi`, `starlette`, `uvicorn`, `pydantic`, `httpx`). Quality/verification tooling is restricted to `pytest`, `pytest-cov`, `ruff`, and GitHub Actions CI.
