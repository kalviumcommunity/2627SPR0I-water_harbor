import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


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
