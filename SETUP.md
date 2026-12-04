# Local Runtime, Setup, and Presentation Guide

## 1. Machine Setup

The following tools are installed and verified:

| Tool | Version |
|---|---|
| Container Runtime | Docker Engine 29.5.2 / Docker Desktop |
| Compose | Docker Compose v5.1.4+ |
| Git | git version 2.39+ / 2.49+ |
| PostgreSQL Client | psql (PostgreSQL) 17+ / 18+ |

### Verification Commands

Run the following commands to verify your local environment:

```bash
docker version --format '{{.Server.Version}}'
docker compose version
git --version
psql --version
```

### Container Runtime Test

```bash
docker run --rm hello-world
```

**Result:** Successful. Docker pulled the `hello-world` image, executed a container, and displayed `Hello from Docker!`. This confirms the Docker client communicates properly with the daemon.

---

## 2. Environment Configuration

### Root Configuration (`.env` for Docker Compose)
Create a `.env` file in the project root directory based on `.env.example`:
- `POSTGRES_USER`: PostgreSQL database user (default: `gowrish` or `postgres`).
- `POSTGRES_PASSWORD`: PostgreSQL database password (default: `waterharbor_dev`).
- `POSTGRES_DB`: PostgreSQL database name (`waterpoint_db`).
- `DATABASE_URL`: Application database connection string.
- `TEST_DATABASE_URL`: Dedicated test database connection string (must be separate from `DATABASE_URL`).
- `DB_POOL_SIZE`: Base connection pool size (default: `10`).
- `DB_MAX_OVERFLOW`: Max overflow connections (default: `20`).
- `DB_STATEMENT_TIMEOUT_MS`: Query execution timeout in milliseconds (default: `30000`).
- `ENVIRONMENT`: Runtime environment (`development`, `test`, or `production`; default: `development`).
- `SESSION_SECRET_KEY`: Signing key for staff sessions; required in production with at least 32 characters.
- `PARTICIPANT_HASH_SECRET`: Dedicated hashing key for student anonymity tokens; must differ from `SESSION_SECRET_KEY`.
- `SESSION_COOKIE_SECURE`: Automatically enforced as `true` in production; auto-detected from HTTPS in development.
- `REPORT_PARTICIPANT_MAX_REQUESTS`: Max reports per student participant cookie per window (default: `5`).
- `REPORT_IP_MAX_REQUESTS`: Max reports per client IP subnet per window (default: `50`).
- `CONFIRMATION_RATE_LIMIT_MAX_REQUESTS`: Max confirmation votes per window (default: `20`).
- `TRUSTED_PROXY_COUNT`: Number of trusted proxy hops (default: `0` for direct traffic; set to `1` behind Nginx/ALB).
- `ENABLE_METRICS`: Exposes Prometheus `/metrics` endpoint for observability (default: `true`).
- `SAME_ORIGIN_DEPLOYMENT`: Enables same-origin reverse proxy mode (default: `false`).

> [!TIP]
> **Database Connection Budgeting Rule (BL-2.4):**
> Ensure `workers * (DB_POOL_SIZE + DB_MAX_OVERFLOW) <= Postgres max_connections`. With 2 uvicorn workers, `2 * (10 + 20) = 60 connections`, well within PostgreSQL's default `100` connection limit.

### Backend Configuration (`backend/.env`)
Create a `.env` file in `backend/` based on `backend/.env.example`:
- `DATABASE_URL`: Connection string for PostgreSQL (e.g., `postgresql+psycopg://postgres:postgres@localhost:5432/waterpoint_db`).
- `TEST_DATABASE_URL`: Dedicated connection string for integration tests (`waterpoint_test_db`).
- `SESSION_SECRET_KEY`: Signing key for staff sessions; required in production with at least 32 characters.
- `PARTICIPANT_HASH_SECRET`: Dedicated hashing secret for student cookies.
- `REPORT_RATE_LIMIT_MAX_REQUESTS` / `REPORT_RATE_LIMIT_WINDOW_SECONDS`: Rate limits for anonymous submissions.
- `CORS_ORIGINS`: JSON array of allowed origins for the Vite dev server and deployed frontend.

### Frontend Configuration (`frontend/.env`)
Create a `.env` file in `frontend/` based on `frontend/.env.example`:
- `VITE_API_URL`: Backend API base URL (`http://localhost:8000` for split local dev; leave blank in same-origin reverse proxy mode).

## Seed campus locations from docs/water_points.md

The location seed is explicit and opt-in. It never runs at application startup.

Run a dry run first:

```powershell
Set-Location backend
$env:DATABASE_URL='postgresql+psycopg://gowrish:waterharbor_dev@localhost:5433/waterpoint_db'
python -m app.cli.seed_campus_locations --doc ..\docs\water_points.md --dry-run
```

Run the real seed from the host virtual environment (the compose PostgreSQL port is `5433`):

```powershell
Set-Location backend
$env:DATABASE_URL='postgresql+psycopg://gowrish:waterharbor_dev@localhost:5433/waterpoint_db'
python -m app.cli.seed_campus_locations --doc ..\docs\water_points.md
```

Running the command again is idempotent: existing sibling names and codes are skipped and staff
renames or edits are never overwritten. The Docker backend image build context is `./backend`, so
`docs/water_points.md` is not copied into that image; use the host command above or mount the docs
directory into a container run.

Verify with:

```bash
curl -s http://localhost:8000/api/campus-locations
```

The documented seed is 6 blocks, 12 floors, and 5 facilities. A repeat seed should report
`0 created, 23 skipped` and the API should retain counts of `block: 6`, `floor: 12`, and
`facility: 5`. Existing locations, including fixtures such as `Central Library`, remain untouched;
staff may deactivate them in the admin UI.

---

## 3. Project Walkthrough & Presentation Guide

### Step 1: Start the Project

1. Open **Docker Desktop** and wait until Docker is running.
2. Open your **Terminal**.
3. Navigate to your project folder:
   ```bash
   cd "/Users/gowrish/Desktop/simulate/2627SPR0I---water_harbor"
   ```
4. Start the entire project using Docker Compose:
   ```bash
   docker compose up --build -d
   ```
5. Check whether all containers are running:
   ```bash
   docker compose ps
   ```
   Verify that `water_harbor_frontend`, `water_harbor_backend`, and `water_harbor_db` are all running and healthy.

---

### Step 2: Open the Project

Open your web browser and navigate to the following endpoints:

| What to Show | URL |
|---|---|
| **Water Harbor Website** | [http://localhost:5173](http://localhost:5173) |
| **Backend API Documentation** | [http://localhost:8000/docs](http://localhost:8000/docs) |

- Start with the website. Demonstrate the key user flows:
  - Campus overview statistics and the latest reported status for each water point.
  - Searching and filtering water points across campus buildings.
  - Submitting a student issue report for an unavailable dispenser.
  - Accessing the Facilities Staff Desk to review reports and record confirmed repairs.

**Status note:** Water-point statuses are based on student-submitted reports and staff updates. The application does not use sensors or independently verify whether a dispenser is currently working.
- **Note:** You do not need to run `npm run dev` or start the backend separately; Docker Compose has already built and started them.

---

### Step 3: If Asked to See the Database

Keep Docker running.

1. Open a second Terminal window and navigate to the project directory:
   ```bash
   cd "/Users/gowrish/Desktop/simulate/2627SPR0I---water_harbor"
   ```
2. Connect to the running PostgreSQL container:
   ```bash
   docker compose exec db psql -U gowrish -d waterpoint_db
   ```
3. Execute the following SQL commands one by one:
   - **Show available tables:**
     ```sql
     \dt
     ```
   - **Show water points:**
     ```sql
     SELECT * FROM water_points;
     ```
   - **Show reported issues:**
     ```sql
     SELECT * FROM issue_reports;
     ```
   - **Exit PostgreSQL:**
     ```sql
     \q
     ```
4. If a table is empty, show its structure instead:
   ```sql
   \d water_points
   ```

---

### Step 4: Show Backend APIs (If Asked)

Open the interactive Swagger UI:
[http://localhost:8000/docs](http://localhost:8000/docs)

- Demonstrate available endpoints:
  - `GET /api/water-points`: List campus water points and their latest status derived from student reports and staff updates.
  - `POST /api/reports`: Anonymous student issue reporting with rate limiting.
  - `POST /api/staff/login`: Staff access key authentication issuing HttpOnly session cookies.
  - `GET /api/staff/reports`: Facilities view of unresolved notices.
  - `PATCH /api/reports/{id}/resolve`: Technician resolution logging with CSRF protection.
- Execute a test request directly in Swagger UI to show real-time responses.

---

### Step 5: Stop the Project After Presentation

Return to your Terminal and run:

```bash
docker compose down
```

> **Warning:** Do not use `docker compose down -v` because that flag deletes the persistent database volume.

---

## 4. Database Connection Budget & Pool Sizing (BL-2.4)

When deploying with multiple Uvicorn workers or container replicas, manage database connections according to the connection budget rule:

$$\text{Total Max Connections} = N_{\text{workers}} \times (\text{DB\_POOL\_SIZE} + \text{DB\_MAX\_OVERFLOW}) \le \text{Postgres } \texttt{max\_connections} - \text{Reserve}$$

Where:
- **`DB_POOL_SIZE`** (default: `10`): Number of persistent connections per worker process maintained in the SQLAlchemy connection pool.
- **`DB_MAX_OVERFLOW`** (default: `20`): Maximum temporary spill-over connections permitted per worker during high load bursts.
- **`DB_POOL_TIMEOUT`** (default: `30` seconds): Seconds to wait before timing out if all connections in the pool and overflow are busy.
- **`DB_POOL_RECYCLE`** (default: `1800` seconds / 30 mins): Maximum age of a connection before being recycled to prevent stale socket accumulation.
- **`DB_STATEMENT_TIMEOUT_MS`** (default: `30000` ms / 30 seconds): PostgreSQL server-side query execution timeout to prevent runaway queries from exhausting connections.
- **Reserve** (typically `5`–`10` connections): Reserved for administrative access, migrations (`alembic`), and health checks.

### Example Sizing Table

| Environment | PostgreSQL `max_connections` | Workers (`WEB_CONCURRENCY`) | `DB_POOL_SIZE` | `DB_MAX_OVERFLOW` | Peak App Connections | Safe Headroom |
|---|---|---|---|---|---|---|
| **Local Dev** | 100 | 1 | 10 | 20 | 30 | 70 |
| **Docker Compose** | 100 | 2 | 10 | 20 | 60 | 40 |
| **Production (Small)** | 100 | 4 | 5 | 10 | 60 | 40 |
| **Managed DB (Free Tier)** | 20 | 1 | 5 | 5 | 10 | 10 |

---

## 5. Optional WhatsApp Reporting Integration (Meta WhatsApp Cloud API)

Students can report unavailable water points via WhatsApp without creating an account. The integration is **disabled by default** (`WHATSAPP_ENABLED=false`) and does not affect local development or tests until credentials are configured.

### Student Message Workflow

1. Student sends a WhatsApp text message in the format:
   ```text
   <Campus Location> - <Issue description>
   ```
   (Delimiters `-`, `:`, `|`, or a newline are also supported.)
2. The backend verifies Meta's `X-Hub-Signature-256` HMAC-SHA256 signature on `POST /api/webhooks/whatsapp`.
3. The location is matched strictly against active campus water points. If the location is missing, unknown, or matches multiple stations ambiguously, the system **never guesses** and replies asking the student to clarify.
4. Valid reports are created through the same `report_service` and stored in PostgreSQL (`issue_reports`) with `source="whatsapp"` so they appear immediately on the public board and staff dashboard alongside website reports (`source="web"`).
5. Webhook retries are deduplicated by a database unique constraint on Meta's message ID (`external_message_id`).
6. The backend replies via the Meta Graph API with the report reference (`Report #<id>`). Raw student phone numbers are **never persisted** and private message contents are **never logged**.

### Required Environment Variables

Configure these separately for the **Backend** and **Frontend** services in your `.env` or Render Dashboard:

#### Backend Service (`water-harbor-backend`)

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (wired automatically from `water-harbor-db` in `render.yaml`) |
| `CORS_ORIGINS` | JSON array of allowed frontend origins using the actual Render frontend URL, e.g. `["https://<your-frontend-service>.onrender.com"]` |
| `WHATSAPP_ENABLED` | Set to `true` to enable webhook endpoints (default: `false`) |
| `WHATSAPP_VERIFY_TOKEN` | Secret string you choose and paste into Meta App Dashboard → WhatsApp → Configuration |
| `WHATSAPP_APP_SECRET` | Meta App Secret (used to verify `X-Hub-Signature-256` on incoming POST webhooks) |
| `WHATSAPP_ACCESS_TOKEN` | Permanent System User access token with `whatsapp_business_messaging` permission (never use a 24-hour temporary dev token in production) |
| `WHATSAPP_PHONE_NUMBER_ID` | Phone Number ID from Meta Developer Portal → WhatsApp → API Setup |
| `WHATSAPP_API_VERSION` | Meta Graph API version (default: `v27.0`) |

#### Frontend Static Site (`water-harbor-frontend`)

| Variable | Description |
|---|---|
| `VITE_API_URL` | Build-time backend HTTPS base URL (no trailing slash), e.g. `https://<your-backend-service>.onrender.com` |
| `VITE_WHATSAPP_REPORT_NUMBER` | Build-time E.164 WhatsApp Business phone number (e.g. `91XXXXXXXXXX`) used to render the scannable QR code and direct mobile chat link on the student dashboard. Leave blank if unconfigured; never embed a Meta sandbox test number in production. |
| `VITE_WHATSAPP_DEFAULT_MESSAGE` | Optional prefilled message template (default: `Block 1 Floor 1 - No water`) |

### Meta Developer Portal & Production Readiness

1. Expose your public **HTTPS** backend URL (or same-origin Nginx URL with TLS) so Meta can reach `https://<your-backend-domain>/api/webhooks/whatsapp`. Plain HTTP and `localhost` are rejected by Meta.
2. In **Meta Developer Portal → App → WhatsApp → Configuration**:
   - **Callback URL:** `https://<your-backend-domain>/api/webhooks/whatsapp`
   - **Verify Token:** exact value of `WHATSAPP_VERIFY_TOKEN`
   - Click **Verify and Save** (triggers `GET /api/webhooks/whatsapp`).
3. Subscribe to the **`messages`** webhook field.
4. For production rollout, attach a verified campus WhatsApp Business phone number (do **not** present Meta's sandbox test number to students), generate a permanent System User access token, and set `VITE_WHATSAPP_REPORT_NUMBER` before building/deploying the frontend.

---

## 6. Deployment (Render Free-Tier Blueprint)

The repository includes a zero-cost `render.yaml` Blueprint (region: `singapore`) that provisions:
- **Free PostgreSQL 17 (`water-harbor-db`, `plan: free`)**
- **Free Docker FastAPI Backend (`water-harbor-backend`, `plan: free`)** — runs `sh /app/render-start.sh`, which executes `alembic upgrade head` before starting Uvicorn and exposes `/ready`.
- **Static React Frontend (`water-harbor-frontend`)** — builds `frontend/dist` with SPA routing.

> **Free-Tier Deployment Limitations**
> - **Idle sleep:** The free backend web service spins down after **15 minutes of inactivity**, causing cold-start latency on the next request.
> - **30-day database expiry:** Render's free PostgreSQL instance **expires after 30 days**.
> - **Storage & backups:** Free PostgreSQL is limited to **1 GB storage** and includes **no automated backups**.
> - **Manual exports required:** Export your database with `pg_dump` before the 30-day expiry window if you need to preserve data.
> - **WhatsApp webhooks unsuitable on free tier:** Because a sleeping free backend can miss or time out Meta webhook deliveries, `WHATSAPP_ENABLED` stays `false` in `render.yaml` and free-tier hosting is **not suitable for reliable always-on WhatsApp webhook production use**.

After connecting the Blueprint and setting the `sync: false` environment variables above:
1. Verify `GET https://<your-backend-service>.onrender.com/ready` returns `200 OK`.
2. Provision campus locations and water points via Render Shell (or locally against the Render `DATABASE_URL`):
   ```bash
   python -m app.cli.init_campus_inventory --file /path/to/campus_inventory.json --dry-run
   python -m app.cli.init_campus_inventory --file /path/to/campus_inventory.json
   ```
3. Provision fresh staff accounts with newly generated access keys (never reuse any previously exposed or test keys):
   ```bash
   python -m app.cli.provision_staff --identifier <staff-id> --display-name "<Full Name>" --role admin
   ```
4. Trigger a frontend rebuild in Render after setting `VITE_API_URL` (and `VITE_WHATSAPP_REPORT_NUMBER` if applicable) so Vite embeds the live values into the static bundle.





