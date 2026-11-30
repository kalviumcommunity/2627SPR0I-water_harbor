# ADR 0001: Same-Origin Deployment Topology via Unified Reverse Proxy

## Status
Accepted

## Context
In previous revisions, the Water Harbor application was deployed using split origins:
- Frontend SPA served on port `5173` (Vite dev server) or port `80` (static container).
- Backend FastAPI service served on port `8000`.

This cross-origin deployment architecture introduced several operational and security problems at multi-user scale:
1. **CORS Overhead:** Every mutating request (`POST`, `PATCH`, `DELETE`) necessitated an HTTP `OPTIONS` preflight round-trip, adding 50–150ms of network latency.
2. **Cookie Restrictions:** Cross-origin cookies require `SameSite=None` and `Secure=true`. In modern browsers with Intelligent Tracking Prevention (Apple Safari ITP) and Google Chrome Privacy Sandbox, third-party and cross-origin cookies face partitioning, silent blocking, or strict storage access prompts.
3. **CSRF Complexity:** Cross-origin cookie transmission increases the attack surface for CSRF, requiring elaborate preflighted header protections.
4. **Proxy & Routing Fragmentation:** Load balancers, API gateways, and TLS certificates had to be provisioned across multiple domains or ports, complicating university firewall configurations and DNS records.

## Decision
We adopt a **Same-Origin Deployment Topology** as the standard deployment model for all staging and production environments:

1. **Unified Reverse Proxy Routing:**
   The frontend web server (Nginx) serves as the primary ingress entrypoint:
   - All static assets and React SPA application routing (`/`, `/staff`, `/report`, etc.) are served directly from the root location.
   - All REST API endpoints under `/api/*` are reverse-proxied internally to `http://backend:8000/api/*`.
   - Infrastructure and observability endpoints (`/health`, `/ready`, `/metrics`) are reverse-proxied internally to the backend service.
   - Client body sizes up to 10 MB are accepted at the proxy layer to accommodate compressed issue photo uploads.

2. **Cookie Flags & Security Guarantees:**
   Because all browser traffic originates from and targets the identical origin:
   - Staff session cookies (`wh_staff_session`), CSRF tokens (`wh_csrf_token`), and anonymous participant hash tokens (`wh_participant`) are issued with `SameSite=Lax` (or `Strict` for staff mutations).
   - In production HTTPS deployments, `Secure=true` is enforced automatically.
   - `HttpOnly` is strictly maintained on sensitive authentication credentials.
   - Third-party cookie blocking in client browsers has zero impact on session stability.

3. **Development Ergonomics:**
   - The Vite development client continues to support local standalone mode via `VITE_API_URL` configuration (`http://localhost:8000`).
   - When `VITE_API_URL` is configured to `""` (empty string) or a relative path, the client automatically defaults to same-origin relative requests.

## Consequences

### Positive
- **Zero CORS Preflights:** Eliminates `OPTIONS` round-trips for student reports, confirmations, and technician resolutions, dramatically improving responsiveness.
- **Robust Cookie Delivery:** 100% reliable cookie delivery across all browsers and privacy modes (Safari iOS, Firefox Total Cookie Protection, Chrome incognito).
- **Single TLS Termination:** Simplifies operations by requiring only one SSL/TLS certificate for the entire platform.
- **Enhanced Security:** Enables strict same-origin CSRF protections and prevents unauthorized origin framing.

### Neutral / Trade-offs
- The frontend reverse proxy container must be kept in sync with upstream service routing if new top-level backend endpoints are introduced.
