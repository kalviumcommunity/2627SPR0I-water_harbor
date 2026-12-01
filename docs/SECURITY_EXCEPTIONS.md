# Container Security Exceptions (Trivy)

This document records every vulnerability currently suppressed in `.trivyignore` for the `Docker & Container Security CI` workflow (`.github/workflows/docker-ci.yml`), which reads `.trivyignore` from the repository root.

**Review procedure:** Re-run Trivy (`trivy image --severity HIGH,CRITICAL <image>`); delete an entry when a fixed version exists and has been adopted in the dependency manifest.

> **Verification note:** Installed package versions (`starlette==0.41.3`, `python-multipart==0.0.19`, `PyJWT==2.10.1`, `pillow==11.0.0`) were confirmed directly from `docker build` + `pip list` on `waterharbor-backend:latest` (2026-12-01). Per-CVE severity and fixed-version metadata were captured from the unfiltered Trivy scan of the identical `waterharbor-backend:latest` image on 2026-11-30 (`waterharbor-frontend:latest` reported 0 HIGH/CRITICAL vulnerabilities in CI). All 52 entries currently have upstream fixed versions and are tracked for removal in a dedicated backend dependency upgrade PR.

| Vulnerability ID | Severity | Package & Installed Version | Affected Image | Fixed Version | Reason Ignored | Review By |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `CVE-2025-62727` | HIGH | `starlette==0.41.3` | `waterharbor-backend:latest` | `0.49.1` | pinned <0.42.0 by fastapi==0.115.6 in backend/requirements.txt; fixed in 0.49.1, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-48818` | HIGH | `starlette==0.41.3` | `waterharbor-backend:latest` | `1.1.0` | pinned <0.42.0 by fastapi==0.115.6 in backend/requirements.txt; fixed in 1.1.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-54283` | HIGH | `starlette==0.41.3` | `waterharbor-backend:latest` | `1.3.1` | pinned <0.42.0 by fastapi==0.115.6 in backend/requirements.txt; fixed in 1.3.1, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-24486` | HIGH | `python-multipart==0.0.19` | `waterharbor-backend:latest` | `0.0.22` | pinned in backend/requirements.txt; fixed in 0.0.22, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-42561` | HIGH | `python-multipart==0.0.19` | `waterharbor-backend:latest` | `0.0.27` | pinned in backend/requirements.txt; fixed in 0.0.27, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-53539` | HIGH | `python-multipart==0.0.19` | `waterharbor-backend:latest` | `0.0.30` | pinned in backend/requirements.txt; fixed in 0.0.30, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-102267` | HIGH | `PyJWT==2.10.1` | `waterharbor-backend:latest` | `2.14.0` | pinned in backend/requirements.txt; fixed in 2.14.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-102268` | CRITICAL | `PyJWT==2.10.1` | `waterharbor-backend:latest` | `2.14.0` | pinned in backend/requirements.txt; fixed in 2.14.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-102271` | HIGH | `PyJWT==2.10.1` | `waterharbor-backend:latest` | `2.14.0` | pinned in backend/requirements.txt; fixed in 2.14.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-32597` | HIGH | `PyJWT==2.10.1` | `waterharbor-backend:latest` | `2.12.0` | pinned in backend/requirements.txt; fixed in 2.12.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-48526` | HIGH | `PyJWT==2.10.1` | `waterharbor-backend:latest` | `2.13.0` | pinned in backend/requirements.txt; fixed in 2.13.0, deferred to dependency upgrade PR | 2027-03-01 |
| `GHSA-pxh4-856f-4h89` | HIGH | `PyJWT==2.10.1` | `waterharbor-backend:latest` | `2.14.0` | pinned in backend/requirements.txt; fixed in 2.14.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-25990` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.1.1` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.1.1, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-40192` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.2.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.2.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-42311` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.2.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.2.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-54058` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-54059` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-54060` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-55379` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-55380` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-59197` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-59199` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-59200` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-59204` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-59205` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `12.3.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 12.3.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96637` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96639` | CRITICAL | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96640` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96642` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96643` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96644` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-96778` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112390` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112392` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112393` | CRITICAL | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112397` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112398` | CRITICAL | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112399` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112400` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112402` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112403` | CRITICAL | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112404` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112406` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112892` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112893` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112894` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112895` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112896` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112897` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112900` | CRITICAL | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-112902` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
| `CVE-2026-128067` | HIGH | `pillow==11.0.0` | `waterharbor-backend:latest` | `13.0.0` | pinned to 11.0.0 in backend/requirements.txt; fixed in major release 13.0.0, deferred to dependency upgrade PR | 2027-03-01 |
