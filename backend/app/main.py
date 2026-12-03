from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging_middleware import CorrelationLoggingMiddleware
from app.core.metrics import metrics_registry
import app.db.session as db_session
from app.routers import campus_locations, health, reports, staff, water_points, whatsapp


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_storage_configuration()
    yield


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)

# Middleware configuration
app.add_middleware(CorrelationLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Router registration
app.include_router(health.router)
app.include_router(campus_locations.router, prefix="/api")
app.include_router(water_points.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(staff.router, prefix="/api")
app.include_router(whatsapp.router, prefix="/api")


@app.get("/")
def root():
    return {"message": "WaterPoint Board API is running"}


@app.get("/metrics")
def metrics():
    """Prometheus exposition format metrics endpoint (BL-4.6b)."""
    if not settings.ENABLE_METRICS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    content = metrics_registry.generate_metrics_text(db_engine=db_session.engine)
    return Response(
        content=content,
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
