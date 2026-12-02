# CLAUDE.md — Appointment Booking & Cancellation Service

You are working on an engineering assessment project implementing an in-memory appointment booking and cancellation REST service in Python.

## Mandatory Operating Instructions

1. **Read Rules First**: Read all applicable files inside `.claude/rules/` before making any code, test, or documentation changes.
2. **Source of Truth**: Treat the assessment specification (the supplied assessment PDF / prompt specification) as the authoritative source of truth. Do not invent conflicting requirements or silently alter existing ones.
3. **No Frontend**: Never introduce React, Angular, Vue, JavaScript, TypeScript, HTML, CSS, or any UI/frontend assets.
4. **Python Exclusively**: Use Python 3.11+ exclusively for all application and test code, strictly adhering to the approved stack (FastAPI, Pydantic, `threading.Lock`, `pytest`, `httpx`, standard `logging`, and in-memory dictionary storage).
5. **Preserve the Booking Invariant**: Never weaken or alter the overlap invariant (`existing.start_time < requested.end_time and requested.start_time < existing.end_time`) for active appointments of the same provider, and always enforce atomic check-and-insert under a shared `threading.Lock`.
6. **Tests Alongside Code**: Write focused automated tests alongside every implementation change, covering happy paths, boundaries, negative cases, state non-mutation on failure, and concurrency.
7. **Verify by Running Tests**: Run the test suite after meaningful changes and after the final edit.
8. **Strict Verification Honesty**: Never claim a test, command, or coverage metric passed without actually executing it and observing the exact output.
9. **Honest AI Usage Records**: Never fabricate, embellish, or omit AI usage records in `docs/AI_USAGE.md`. Record actual prompts, real decisions, and genuine verification steps.
10. **Synchronized Documentation**: Keep `README.md` and all files in `docs/` (`DESIGN.md`, `ASSUMPTIONS.md`, `AI_USAGE.md`, `TEST_REPORT.md`, `LIMITATIONS.md`) strictly synchronized with the actual implementation and executed test results.
11. **Minimalism**: Avoid unnecessary abstractions, design patterns, frameworks, external services, or extra dependencies.
12. **Repository Safety**: Never commit, push, or delete project files without explicit user approval.
