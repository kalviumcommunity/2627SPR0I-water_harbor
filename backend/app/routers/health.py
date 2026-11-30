import logging
import os
from typing import Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


def check_database_migration_head(db: Session) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Inspects whether the database has applied all Alembic migrations up to head.
    Returns (matches, current_rev, head_rev).
    """
    try:
        from alembic.config import Config
        from alembic.migration import MigrationContext
        from alembic.script import ScriptDirectory

        current_dir = os.path.dirname(os.path.abspath(__file__))
        backend_dir = os.path.dirname(os.path.dirname(current_dir))
        ini_candidates = [
            os.path.join(backend_dir, "alembic.ini"),
            os.path.join(os.getcwd(), "backend", "alembic.ini"),
            os.path.join(os.getcwd(), "alembic.ini"),
        ]
        ini_path = next((p for p in ini_candidates if os.path.exists(p)), "alembic.ini")

        cfg = Config(ini_path)
        script_dir = os.path.join(os.path.dirname(os.path.abspath(ini_path)), "alembic")
        if os.path.exists(script_dir):
            cfg.set_main_option("script_location", script_dir)

        script = ScriptDirectory.from_config(cfg)
        head_rev = script.get_current_head()

        context = MigrationContext.configure(db.connection())
        current_rev = context.get_current_revision()

        return (current_rev == head_rev, current_rev, head_rev)
    except Exception as exc:
        logger.error("Failed checking migration head: %s", exc, exc_info=True)
        return False, None, None


@router.get("/health")
def health():
    """Liveness probe indicating API service is running."""
    return {"status": "healthy"}


@router.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    """
    Verify PostgreSQL connectivity using SQLAlchemy.
    Executes a query to ensure database engine and connection pool are healthy.
    Maps OperationalError to 503 Service Unavailable with a generic message,
    logging detailed error context server-side without leaking internals.
    """
    try:
        result = db.execute(text("SELECT 1")).scalar()
        if result != 1:
            raise Exception("Unexpected query result")
        return {"status": "healthy", "database": "connected"}
    except OperationalError as exc:
        logger.error("Database operational error during health check: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed",
        )
    except Exception as exc:
        logger.error("Unexpected error during database health check: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed",
        )


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    """
    Readiness probe for container orchestrators and reverse proxies.
    Verifies that the database is reachable and that all Alembic migrations
    have reached the expected head revision.
    Returns HTTP 200 when ready, HTTP 503 when not ready.
    """
    try:
        result = db.execute(text("SELECT 1")).scalar()
        if result != 1:
            raise Exception("Unexpected query result")
    except Exception as exc:
        logger.error("Readiness check failed database connectivity: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed",
        )

    is_at_head, current_rev, head_rev = check_database_migration_head(db)
    if not is_at_head:
        logger.warning(
            "Readiness check failed: database migration revision '%s' does not match head '%s'",
            current_rev,
            head_rev,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database migration not ready (current: {current_rev}, expected: {head_rev})",
        )

    return {
        "status": "ready",
        "database": "connected",
        "migration": "up-to-date",
        "revision": head_rev,
    }
