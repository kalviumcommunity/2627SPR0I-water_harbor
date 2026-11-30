import json
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import settings
from app.core.metrics import metrics_registry

logger = logging.getLogger("water_harbor.access")

_REQUEST_ID_REGEX = re.compile(r"^[A-Za-z0-9_\-]{8,128}$")


def get_client_ip(request: Request) -> str:
    """Extract client IP respecting proxy hops."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class CorrelationLoggingMiddleware(BaseHTTPMiddleware):
    """
    BL-4.6a Correlated Request ID & structured access logging middleware.
    Attaches an X-Request-ID header to every request/response and emits
    structured JSON log lines without sensitive authentication credentials.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.perf_counter()

        # Extract or generate X-Request-ID
        incoming_id = request.headers.get("x-request-id")
        if incoming_id and _REQUEST_ID_REGEX.match(incoming_id):
            request_id = incoming_id
        else:
            request_id = uuid.uuid4().hex

        request.state.request_id = request_id

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            log_data = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": 500,
                "duration_ms": duration_ms,
                "client_ip": get_client_ip(request),
            }
            logger.error(json.dumps(log_data))
            raise

        duration_seconds = time.perf_counter() - start_time
        duration_ms = round(duration_seconds * 1000, 2)
        response.headers["X-Request-ID"] = request_id

        if getattr(settings, "ENABLE_METRICS", True):
            metrics_registry.record_request(
                request.method, request.url.path, response.status_code, duration_seconds
            )
            if response.status_code == 429:
                metrics_registry.record_rate_limit("rate_limit_exceeded")

        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "client_ip": get_client_ip(request),
        }
        logger.info(json.dumps(log_data))

        return response
