"""
Meta WhatsApp Cloud API webhook endpoints.

- ``GET /api/webhooks/whatsapp``: Meta webhook verification handshake.
- ``POST /api/webhooks/whatsapp``: Inbound student message handler with strict
  HMAC-SHA256 ``X-Hub-Signature-256`` verification.

Disabled by default until ``WHATSAPP_ENABLED=true`` and required Meta
credentials are configured via environment variables.
"""
import hmac
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.services.whatsapp_service import (
    WhatsAppClientProtocol,
    get_whatsapp_client,
    verify_meta_signature,
    whatsapp_service,
)

router = APIRouter(prefix="/webhooks/whatsapp", tags=["WhatsApp Webhook"])


@router.get("", response_class=PlainTextResponse)
def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Verify webhook ownership for Meta WhatsApp Cloud API setup."""
    if not settings.WHATSAPP_ENABLED or not settings.WHATSAPP_VERIFY_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="WhatsApp reporting integration is not enabled.",
        )

    if (
        hub_mode != "subscribe"
        or not hub_verify_token
        or not hub_challenge
        or not hmac.compare_digest(hub_verify_token, settings.WHATSAPP_VERIFY_TOKEN)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="WhatsApp webhook verification failed.",
        )

    return PlainTextResponse(content=hub_challenge, status_code=status.HTTP_200_OK)


@router.post("")
async def receive_whatsapp_webhook(
    request: Request,
    db: Session = Depends(get_db),
    whatsapp_client: WhatsAppClientProtocol = Depends(get_whatsapp_client),
):
    """
    Receive inbound WhatsApp Cloud API events.
    Validates ``X-Hub-Signature-256`` over the raw request payload before parsing.
    """
    if not settings.whatsapp_is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="WhatsApp reporting integration is not enabled.",
        )

    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_meta_signature(raw_body, signature, settings.WHATSAPP_APP_SECRET):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid WhatsApp webhook signature.",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON webhook payload.",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload must be a JSON object.",
        )

    summary = whatsapp_service.process_webhook_payload(db, payload, whatsapp_client)
    return {"status": "ok", **summary}
