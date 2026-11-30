# ── backend/Dockerfile ─────────────────────────────────────────────────────
# Multi-stage build: install deps in a build stage, copy artefacts only.
#
# Base image: slim official Python 3.12 (matches local dev environment).
# psycopg[binary] bundles its own libpq, so no extra apt packages needed.
# ---------------------------------------------------------------------------

# ── Stage 1: dependency install ─────────────────────────────────────────────
FROM python:3.12-slim AS deps

WORKDIR /install

# Install build tooling required by some psycopg binary wheels on some arches
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install/pkg -r requirements.txt


# ── Stage 2: runtime image ──────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Upgrade base packages to resolve known OS CVEs
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages from build stage
COPY --from=deps /install/pkg /usr/local

# Copy application source
COPY . .

# Non-root user for least-privilege execution
RUN useradd --no-create-home --shell /bin/false appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request, os, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/ready').getcode() == 200 else 1)"

# Start Uvicorn honoring $PORT and worker concurrency ($WEB_CONCURRENCY / $UVICORN_WORKERS)
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers ${WEB_CONCURRENCY:-${UVICORN_WORKERS:-1}}"]
