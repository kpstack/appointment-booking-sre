# Limitations & Follow-Up Risks

This document clearly separates the intentional limitations of the current assessment implementation from recommendations for a future production system.

## Current Implementation Limitations

### 1. In-Memory Volatility & Restart Data Loss
- All appointments are held in a Python `dict` inside `AppointmentStore`.
- Restarting, crashing, or redeploying the server wipes all active and cancelled appointments.

### 2. Single-Process Locking Only
- Concurrency safety relies on Python's `threading.Lock` within one OS process.
- Running the application with multiple worker processes (e.g., `uvicorn --workers 4` or multiple container replicas behind a load balancer) creates separate memory spaces and separate locks, allowing double-bookings across workers.

### 3. Lock Contention Across Independent Providers
- A single global `threading.Lock` serializes booking and cancellation operations across all providers.
- While lock hold times are tiny in memory, under high multi-provider contention this prevents concurrent bookings for unrelated providers from executing in parallel.

### 4. Linear Conflict Scan & Unbounded Memory Growth
- Conflict checking scans active appointments in `O(N)` time, and cancelled appointments are retained indefinitely in memory.
- Over long uptime without eviction or indexing, both memory footprint and per-booking scan latency grow linearly with total historical appointments.

### 5. No Persistent Audit History or Observability Stack
- Only `created_at` and `cancelled_at` timestamps are retained in memory alongside standard Python `logging` output to stdout/stderr.
- There is no durable audit log, structured metrics export, or distributed tracing.

### 6. No Authentication, Authorization, or Rate Limiting
- Endpoints are completely unauthenticated; any client with network reachability can book for any `provider_id` or cancel any known `appointment_id`.
- There is no input rate limiting or tenant isolation.

---

## Future Production Recommendations (Not Implemented)

The items below are intentionally omitted from this assessment build and would be required before production deployment:

1. **Durable Transactional Storage**: Replace `AppointmentStore` with a relational database (e.g., PostgreSQL) using exclusion constraints (such as `EXCLUDE USING gist (provider_id WITH =, tstzrange(start_time, end_time, '[)') WITH &&) WHERE (status = 'ACTIVE')`) or `SERIALIZABLE` / row-level locking (`SELECT ... FOR UPDATE`) to enforce the booking invariant across multiple application instances.
2. **Per-Provider Indexing / Partitioning**: Index appointments by `(provider_id, start_time)` to avoid full-table scans on conflict checks.
3. **Authentication & Authorization**: Add OAuth2/JWT authentication and verify caller permissions before creating or cancelling appointments.
4. **Idempotency Keys**: Support client-supplied idempotency keys on `POST /appointments` and `POST /appointments/{id}/cancel` to make network retries safe.
5. **Operational Readiness**: Add structured JSON logging, Prometheus/OpenTelemetry metrics, readiness/liveness probes, and graceful shutdown handling.
