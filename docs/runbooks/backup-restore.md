# Disaster Recovery Runbook: Backup & Restoration Procedures (BL-1.7)

**Document Version:** 1.0  
**Scope:** Campus WaterPoint Board (PostgreSQL Database & Persistent Object Storage)  
**Target RPO (Recovery Point Objective):** $\le 1\text{ hour}$  
**Target RTO (Recovery Time Objective):** $\le 15\text{ minutes}$  

---

## 1. Overview & Failure Scenarios

This runbook outlines operational procedures to protect and recover the Water Harbor platform in the event of:
1. **Catastrophic Hardware / Infrastructure Failure:** Loss of physical database host, cloud container host, or corrupted storage volumes.
2. **Data Corruption or Accidental Deletion:** Accidental table dropping, unauthorized data mutation, or software defect causing corrupted state.
3. **Security Incident:** Compromised credentials or ransomware necessitating restoration to a verified clean snapshot.

---

## 2. Protected State Components

The Water Harbor platform maintains state in two decoupled layers:

| Component | Storage Type | Content |
|---|---|---|
| **PostgreSQL Database** | Relational Database | Campus locations hierarchy, water points, issue reports, confirmation history, staff accounts, revoked sessions, audit events, and Alembic migration state. |
| **Report Photos** | Object Storage (S3 / Local) | Uploaded student dispenser issue photos referenced by URI in the `reports` table. |

---

## 3. Backup Procedures

### 3.1. Logical PostgreSQL Dump (`pg_dump`)

Logical backups are captured using PostgreSQL's compressed custom archive format (`-Fc`), enabling parallel restoration, schema/table selective extraction, and built-in compression.

#### Docker Compose Environment (Local / Staging)
```bash
# Set timestamp and backup filename
BACKUP_TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="./backups/waterpoint_db_${BACKUP_TIMESTAMP}.dump"
mkdir -p ./backups

# Execute pg_dump within the db container
docker compose exec -T db pg_dump \
  -U gowrish \
  -d waterpoint_db \
  -Fc \
  -Z 6 \
  -f "/tmp/backup.dump"

# Copy backup archive out of container and calculate SHA256 checksum
docker compose cp db:/tmp/backup.dump "$BACKUP_FILE"
sha256sum "$BACKUP_FILE" > "${BACKUP_FILE}.sha256"
echo "✅ Backup successfully created at ${BACKUP_FILE}"
```

#### Production Environment (Direct PostgreSQL / PaaS)
```bash
pg_dump "$DATABASE_URL" \
  -Fc \
  -Z 6 \
  --no-owner \
  --no-privileges \
  -f "/var/backups/waterpoint_db_${BACKUP_TIMESTAMP}.dump"
```

---

## 4. Retention Policy

Backups must be encrypted at rest (AES-256) and retained according to the Grandfather-Father-Son (GFS) schedule:

| Tier | Frequency | Retention Window | Storage Tier |
|---|---|---|---|
| **Hourly Snapshots** | Every 60 minutes | 24 Hours | High Performance (S3 Standard / Hot) |
| **Daily Full Dumps** | Daily at 02:00 UTC | 14 Days | Standard S3 |
| **Weekly Dumps** | Every Sunday | 8 Weeks | Infrequent Access (S3-IA) |
| **Monthly Dumps** | 1st of each month | 12 Months | Glacier / Archive |

Automated lifecycle management rules in AWS S3 or Cloudflare R2 automatically transition or expire backup objects past their retention window.

---

## 5. Verification & Integrity Auditing

Backups that have not been tested for restoration cannot be trusted. Weekly automated restore drills must execute against a transient test container:

```bash
# 1. Verify SHA-256 checksum
sha256sum -c "${BACKUP_FILE}.sha256"

# 2. Restore into transient verification database
docker compose exec -T db createdb -U gowrish waterpoint_verify_db
docker compose exec -T db pg_restore \
  -U gowrish \
  -d waterpoint_verify_db \
  --clean \
  --if-exists \
  "/tmp/backup.dump"

# 3. Verify row counts and Alembic version
docker compose exec -T db psql -U gowrish -d waterpoint_verify_db -c "
  SELECT count(*) AS water_points_count FROM water_points;
  SELECT count(*) AS reports_count FROM reports;
  SELECT version_num FROM alembic_version;
"

# 4. Tear down verification database
docker compose exec -T db dropdb -U gowrish waterpoint_verify_db
```

---

## 6. Step-by-Step Restoration Runbook

In a disaster scenario, follow these steps in exact sequence:

### Step 1: Declare Incident & Enable Maintenance Mode
Notify the engineering lead and switch the reverse proxy into maintenance mode to prevent incoming mutations from generating split-brain state:
```bash
# Switch Nginx reverse proxy to maintenance mode (returns HTTP 503)
touch /usr/share/nginx/html/maintenance.on
```

### Step 2: Stop Backend API Service
Halt API traffic to terminate all active database connections:
```bash
docker compose stop backend
```

### Step 3: Select and Verify Target Backup Archive
Identify the latest healthy backup file and verify cryptographic integrity:
```bash
LATEST_BACKUP=$(ls -t ./backups/*.dump | head -n 1)
sha256sum -c "${LATEST_BACKUP}.sha256"
```

### Step 4: Execute Database Restoration
Restore the database schema, indexes, and tables:
```bash
docker compose cp "$LATEST_BACKUP" db:/tmp/restore.dump

docker compose exec -T db pg_restore \
  -U gowrish \
  -d waterpoint_db \
  --clean \
  --if-exists \
  --no-owner \
  --no-privileges \
  "/tmp/restore.dump"
```

### Step 5: Execute Pending Database Migrations
If the backup was created prior to a software update, apply forward migrations:
```bash
docker compose run --rm migrate
```

### Step 6: Verify Service Health & Readiness
Start the backend container and execute readiness checks:
```bash
docker compose start backend

# Verify container readiness probe
curl -f -s http://localhost:8000/ready | jq .
# Expected output: {"status":"ready","database":"connected","alembic_head":"current"}

# Verify operational health check
curl -f -s http://localhost:8000/health | jq .
```

### Step 7: Disable Maintenance Mode & Resume Public Traffic
```bash
# Remove maintenance marker
rm -f /usr/share/nginx/html/maintenance.on

# Confirm frontend accessibility
curl -I http://localhost:5173/
```

### Step 8: Post-Incident Review
1. Calculate exact data loss window between backup timestamp and incident time.
2. Log incident timeline, root cause, and remediation steps in the operational post-mortem repository.
