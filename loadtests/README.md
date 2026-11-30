# Water Harbor K6 Load Testing Suite (BL-4.5)

This directory contains automated performance and load testing scenarios built for [k6](https://k6.io/).

> [!WARNING]
> **Safety Notice:** Never run these load tests against production databases or production server environments. Run only against isolated staging or dedicated Docker compose test environments.

---

## Scenarios Overview

| Scenario | File | Description | Target Performance Thresholds |
|---|---|---|---|
| **Scenario A** | `scenario_a_browse.js` | Directory browsing, ETag conditional 304 caching, and campus location tree loading. | p95 < 150ms, 0% server errors |
| **Scenario B** | `scenario_b_report.js` | Student issue filing with photo payload and origin security verification. | p95 < 400ms, rate limiter 429 handled |
| **Scenario C** | `scenario_c_confirm.js` | Anonymous confirmation storms from multiple concurrent participant cookies. | p95 < 250ms, rate limiter 429 handled |
| **Scenario D** | `scenario_d_staff_queue.js` | Facilities technician queue polling, keyset cursor pagination, and `assigned=me` filters. | p95 < 200ms, 0% server errors |
| **Scenario E** | `scenario_e_resolve_race.js` | Concurrent resolution races on active reports validating atomic lock / 409 conflict. | 100% of races return exactly 1x 200 and Nx 409 |
| **Scenario F** | `scenario_f_mixed.js` | Peak campus load realistic mixed traffic model (70% browse, 15% confirm, 10% queue, 4% report, 1% resolve). | p95 < 300ms across all endpoints, 0% 5xx |

---

## Prerequisites

1. Start your local test environment (or run via Docker):
   ```bash
   docker compose up -d
   ```
2. Seed the database with realistic scale test data:
   ```bash
   python loadtests/seed.py --base-url http://localhost:8000
   ```
3. Install k6 if running locally:
   - macOS: `brew install k6`
   - Linux: `sudo apt install k6`
   - Windows: `choco install k6` or `winget install k6`
   - Alternatively run via Docker: `docker run --rm -i grafana/k6 run - < loadtests/scenario_a_browse.js`

---

## Running Load Tests

### Running Individual Scenarios

```bash
# Scenario A: Directory Browsing
k6 run loadtests/scenario_a_browse.js

# Scenario B: Student Report Submission
k6 run loadtests/scenario_b_report.js

# Scenario C: Confirmation Storms
k6 run loadtests/scenario_c_confirm.js

# Scenario D: Staff Queue Polling
k6 run loadtests/scenario_d_staff_queue.js

# Scenario E: Resolution Concurrency Race
k6 run loadtests/scenario_e_resolve_race.js

# Scenario F: Mixed Peak Campus Traffic
k6 run loadtests/scenario_f_mixed.js
```

### Configurable Environment Variables

Every scenario supports the following environment variables:
- `BASE_URL`: API root URL (default: `http://localhost:8000`)
- `ORIGIN`: Request Origin header for CSRF verification (default: `http://localhost:5173`)
- `VUS`: Virtual users (overrides scenario default)
- `DURATION`: Test duration (e.g., `30s`, `2m`)

Example:
```bash
k6 run -e BASE_URL=http://localhost:8000 -e VUS=50 -e DURATION=1m loadtests/scenario_a_browse.js
```
