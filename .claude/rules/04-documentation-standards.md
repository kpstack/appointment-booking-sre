# 04 — Documentation Standards

## Accuracy & Synchronization
- Every document (`README.md`, `docs/DESIGN.md`, `docs/ASSUMPTIONS.md`, `docs/TEST_REPORT.md`, `docs/LIMITATIONS.md`) must accurately reflect the actual code, endpoints, HTTP codes, and schemas currently implemented.
- Never describe planned or hypothetical features as implemented.

## Required Content
- Document all API contracts with exact request/response JSON shapes and status codes.
- Explicitly list all assumptions (UTC normalization, naive timestamp rejection, half-open intervals, soft-cancel retention, single-process lock scope).
- Clearly separate current assessment limitations (in-memory volatility, single-process `threading.Lock`, no auth, no multi-worker safety) from potential future production recommendations.
- Never claim production readiness, distributed locking, or horizontal scalability.
- Include copy-pasteable, locally verified setup, run, and test commands in `README.md`.
- Only report exact test counts, environment details, Python version, and execution outputs actually observed in `docs/TEST_REPORT.md`.
