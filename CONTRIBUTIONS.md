# Water Harbor Contributions & Multi-User Scale Architecture

## Team Details
- **Campus:** CHRIST (Deemed to be University), Bengaluru (CHR)
- **Squad:** 62
- **Team:** 03
- **Sprint:** 2627SPR0I

### Team Members
- **Gowrishankar S** ([@Gowrish31](https://github.com/Gowrish31)) — Full-stack engineering, PostgreSQL schema design, and load testing.
- **Paul Joe Koshy** ([@pauljoe2k](https://github.com/pauljoe2k)) — Backend architecture, security engineering, and UI/UX systems.

---

## Multi-User Scale Readiness Implementation (Sprint 2627SPR0I)

The team completed 48 backlog tasks across 8 core phases to harden the Water Harbor platform for campus-wide multi-user concurrency:

### Phase A — Critical Scalability & Concurrency Fixes
- **BL-1.1:** Complete fetching stopgap with pagination helper and client consumption.
- **BL-2.2:** Atomic issue resolution with row-level locking (`SELECT FOR UPDATE`) and 409 Conflict handling.
- **BL-1.6:** Modular health checks (`/health`, `/health/db`) with sanitized database error messages.
- **BL-1.4a & BL-1.4b:** Container readiness probe (`/ready`), configurable `$PORT`, and worker concurrency (`WEB_CONCURRENCY`).
- **BL-1.5:** Dedicated database migration service in Docker Compose (`migrate`).

### Phase B — Connection Management & Security Hardening
- **BL-2.4:** Database connection pool budgeting (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_STATEMENT_TIMEOUT_MS`).
- **BL-1.3a & BL-1.3b:** Trusted proxy hop filtering (`TRUSTED_PROXY_COUNT`) and multi-tier rate limiting (participant cookie + IP).
- **BL-1.8:** Dependency segregation (`requirements.txt`, `requirements-dev.txt`, and audit verification).
- **BL-3.3a & BL-4.7a:** Visibility-aware polling pauses, request sequence guards, and granular optimistic rollbacks.
- **BL-2.3:** Bounded asynchronous threadpool offloading for report photo decoding.

### Phase C — State & Distributed Synchronization
- **BL-2.1:** PostgreSQL-backed atomic distributed rate limiter with fail-open and fail-closed policies.
- **BL-2.5:** Revoked session token blacklist with cryptographic invalidation on logout.
- **BL-2.6a & BL-2.6b:** Role-based access control (`admin` vs `technician`) protecting campus location and water point mutations.
- **BL-2.10:** Segregated participant hashing secret with mandatory production validation.
- **BL-2.9:** Campus location tree concurrency protection using advisory transactional locks (`pg_advisory_xact_lock`) and `If-Match` headers.
- **BL-2.7:** Direct identifier credential lookup for constant-time staff authentication.
- **BL-2.8:** Bounded confirmation history storage cap (5 max stored) and high-density "+5" visual indicators.

### Phase D — Database Indexing & Query Optimization
- **BL-3.1:** Composite and partial performance indexes (`uq_active_report_per_water_point`, `ix_reports_active_created_at`, `ix_reports_assigned_staff_id`).
- **BL-3.6:** Relational check constraints enforcing status enum integrity.
- **BL-1.1:** SQL-computed lateral water point availability via `DISTINCT ON` aggregation.
- **BL-3.2:** Keyset cursor pagination for issue reports.
- **BL-3.5:** Filtered staff queue endpoint supporting `assigned=me` parameter.
- **BL-3.4:** Campus location hierarchy loading in a single SQL query.
- **BL-3.3b:** Conditional HTTP caching with `ETag` and `304 Not Modified` responses.

### Phase E — Automated Testing & Quality Assurance
- **BL-4.2:** PostgreSQL concurrency test harness supporting multi-session transactions and failure injection.
- **BL-4.1a, BL-4.1b, BL-4.1c:** Concurrency scenarios, infrastructure failure injection, and session lifecycle test suites.
- **BL-4.4a & BL-4.4b:** Automated GitHub Actions CI with `ruff`, `pip-audit`, Docker container builds, and Trivy CVE scanning.
- **BL-4.6a & BL-4.6b:** Correlated Request ID logging middleware (`X-Request-ID`) and Prometheus metrics exposition (`/metrics`).
- **BL-4.5:** Automated K6 load testing suite for scenarios A through F.
- **BL-4.3:** End-to-end Playwright browser automation suite with mobile and accessibility coverage.
- **BL-4.7b:** Vitest unit test suite covering double-submission locks, status badges, and optimistic rollbacks.

### Phase F — Deployment Topology & Operational Runbooks
- **BL-1.2:** Same-origin deployment topology via unified Nginx reverse proxy (ADR 0001).
- **BL-0.2:** Documentation and configuration synchronization across all environments.
- **BL-1.7:** Disaster recovery backup and restoration runbook.
