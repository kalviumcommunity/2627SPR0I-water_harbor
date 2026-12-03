# Container Security Exceptions (Trivy)

This document records any vulnerabilities suppressed in `.trivyignore` for the `Docker & Container Security CI` workflow (`.github/workflows/docker-ci.yml`), which reads `.trivyignore` from the repository root.

**Review procedure:** Re-run Trivy (`trivy image --severity HIGH,CRITICAL <image>`); delete an entry when a fixed version exists and has been adopted in the dependency manifest.

## Active Exceptions

None. There are currently **0 active Trivy exceptions**.

## Resolved Exceptions History

All 52 previously deferred `HIGH`/`CRITICAL` CVEs in `waterharbor-backend:latest` were resolved and removed from `.trivyignore` by upgrading `backend/requirements.txt` to patched stable versions:

- `fastapi`: `0.115.6` → `0.165.0`
- `starlette`: `0.41.3` → `1.10.0` (3 HIGH CVEs resolved)
- `uvicorn[standard]`: `0.32.1` → `0.55.0`
- `python-multipart`: `0.0.19` → `0.0.34` (3 HIGH CVEs + 6 PYSEC advisories resolved)
- `python-dotenv`: `1.2.1` → `1.2.4` (1 PYSEC advisory resolved)
- `PyJWT`: `2.10.1` → `2.15.1` (1 CRITICAL + 5 HIGH CVEs + 18 PYSEC/GHSA advisories resolved)
- `Pillow`: `11.0.0` → `13.0.0` (5 CRITICAL + 35 HIGH CVEs resolved)
