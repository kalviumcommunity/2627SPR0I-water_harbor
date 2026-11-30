from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db
from app.routers import campus_locations, health, reports, staff, water_points


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_storage_configuration()
    yield


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)

# Middleware configuration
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


@app.get("/")
def root():
    return {"message": "WaterPoint Board API is running"}
