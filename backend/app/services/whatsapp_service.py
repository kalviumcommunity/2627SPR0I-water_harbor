"""
Meta WhatsApp Cloud API reporting service for Campus WaterPoint Board.

Security & privacy guarantees:
- Verifies ``X-Hub-Signature-256`` HMAC-SHA256 signatures on all POST webhooks.
- Never persists raw student phone numbers (``wa_id``) in PostgreSQL.
- Never logs raw phone numbers or private student message contents.
- Deduplicates webhook retries using the unique ``external_message_id`` column.
- Matches locations strictly against active campus water points and never guesses
  when a location query is ambiguous.
"""
import hashlib
import hmac
import json
import logging
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Protocol, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.report import ReportSource
from app.models.water_point import WaterPoint
from app.repositories.report_repository import report_repo
from app.schemas.report import IssueReportCreate
from app.services.report_service import report_service
from app.services.water_point_service import water_point_service

logger = logging.getLogger(__name__)

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_DELIMITER_RE = re.compile(r"\s*(?:\r?\n|\s+-\s+|\s*\|\s*|:\s*)\s*")


class WhatsAppClientProtocol(Protocol):
    def send_text_message(self, recipient_wa_id: str, body: str) -> bool: ...


class MetaWhatsAppClient:
    """
    Minimal stdlib HTTP client for Meta WhatsApp Cloud API outbound replies.
    Never logs recipient phone numbers or message bodies.
    """

    def __init__(
        self,
        access_token: str,
        phone_number_id: str,
        api_version: str = "v21.0",
        base_url: str = "https://graph.facebook.com",
        timeout_seconds: float = 10.0,
    ) -> None:
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.api_version = api_version
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def send_text_message(self, recipient_wa_id: str, body: str) -> bool:
        if not recipient_wa_id or not body:
            return False

        url = f"{self.base_url}/{self.api_version}/{self.phone_number_id}/messages"
        payload = json.dumps(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": recipient_wa_id,
                "type": "text",
                "text": {"preview_url": False, "body": body},
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                status_code = getattr(resp, "status", 200)
                logger.info("WhatsApp reply dispatched (http_status=%s)", status_code)
                return 200 <= status_code < 300
        except urllib.error.HTTPError as exc:
            logger.warning("WhatsApp reply rejected by Meta API (http_status=%s)", exc.code)
            return False
        except Exception:
            logger.warning("WhatsApp reply transport error")
            return False


def get_whatsapp_client() -> WhatsAppClientProtocol:
    """FastAPI dependency returning the configured Meta WhatsApp Cloud API client."""
    return MetaWhatsAppClient(
        access_token=settings.WHATSAPP_ACCESS_TOKEN or "",
        phone_number_id=settings.WHATSAPP_PHONE_NUMBER_ID or "",
        api_version=settings.WHATSAPP_API_VERSION,
        base_url=settings.WHATSAPP_GRAPH_API_BASE_URL,
    )


def verify_meta_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    app_secret: Optional[str],
) -> bool:
    """
    Verify Meta's ``X-Hub-Signature-256: sha256=<hex>`` header using constant-time
    HMAC-SHA256 comparison against ``WHATSAPP_APP_SECRET``.
    """
    if not app_secret or not signature_header:
        return False
    prefix = "sha256="
    if not signature_header.startswith(prefix):
        return False
    provided_sig = signature_header[len(prefix) :].strip().lower()
    if not provided_sig:
        return False
    expected_sig = hmac.new(
        app_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(provided_sig, expected_sig)


def _normalize_text(value: str) -> str:
    return _NON_ALNUM_RE.sub(" ", (value or "").lower()).strip()


def _tokenize(value: str) -> List[str]:
    norm = _normalize_text(value)
    return [tok for tok in norm.split(" ") if tok]


def _water_point_search_fields(wp: WaterPoint) -> Tuple[List[str], set]:
    """
    Build normalized candidate phrases and the combined token set for an active
    water point using its name, location, building, and hierarchical location_path.
    """
    path_items = getattr(wp, "location_path", None) or []
    path_names = [item["name"] for item in path_items if item.get("name")]

    phrases: List[str] = []
    for raw in [
        wp.name,
        wp.location,
        " ".join(path_names) if path_names else "",
        f"{wp.building} {wp.name}" if wp.building else "",
        f"{wp.building} {wp.location}" if wp.building else "",
    ]:
        norm = _normalize_text(raw)
        if norm and norm not in phrases:
            phrases.append(norm)

    tokens = set()
    for p in phrases:
        tokens.update(p.split(" "))
    if wp.building:
        tokens.update(_tokenize(wp.building))

    return phrases, tokens


def match_water_point(
    db: Session,
    location_query: str,
) -> Tuple[Optional[WaterPoint], List[WaterPoint]]:
    """
    Match a student's location query against active water points.

    Returns ``(matched_wp, candidates)``:
    - Exact unique match -> ``(wp, [wp])``
    - Ambiguous (> 1 candidates) -> ``(None, candidates)`` (NEVER guesses)
    - No match -> ``(None, [])``
    """
    norm_query = _normalize_text(location_query)
    if not norm_query:
        return None, []

    active_points = water_point_service.list_water_points(
        db,
        skip=0,
        limit=500,
        include_inactive=False,
    )
    if not active_points:
        return None, []

    # Tier 1: Exact normalized match on name or full location path
    tier1: List[WaterPoint] = []
    # Tier 2: Exact normalized match on any candidate phrase (e.g. location or building + name)
    tier2: List[WaterPoint] = []
    # Tier 3: Substring / all-tokens containment match
    tier3: List[WaterPoint] = []

    query_tokens = set(_tokenize(location_query))

    for wp in active_points:
        phrases, token_set = _water_point_search_fields(wp)
        norm_name = _normalize_text(wp.name)
        path_items = getattr(wp, "location_path", None) or []
        norm_path = _normalize_text(" ".join(item["name"] for item in path_items if item.get("name")))

        if norm_query == norm_name or (norm_path and norm_query == norm_path):
            tier1.append(wp)
            continue

        if norm_query in phrases:
            tier2.append(wp)
            continue

        if query_tokens and (
            query_tokens.issubset(token_set)
            or any(norm_query in p for p in phrases)
        ):
            tier3.append(wp)

    for bucket in (tier1, tier2, tier3):
        if len(bucket) == 1:
            return bucket[0], bucket
        if len(bucket) > 1:
            return None, bucket

    return None, []


def parse_whatsapp_report_text(text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract ``(location_query, issue_description)`` from a student WhatsApp text.

    Supported formats:
    - ``<Location> - <Issue description>``
    - ``<Location>: <Issue description>``
    - ``<Location> | <Issue description>``
    - ``<Location>\\n<Issue description>``
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return None, None

    parts = _DELIMITER_RE.split(cleaned, maxsplit=1)
    if len(parts) == 2:
        location_part = parts[0].strip(" -:|")
        desc_part = parts[1].strip()
        return (location_part or None), (desc_part or None)

    return cleaned, None


def _build_format_help_message() -> str:
    return (
        "Please include both the campus location and a brief issue description.\n"
        "Format: <Campus Location> - <Issue description>\n"
        "Example: Block A 1st Floor - No water dispensing"
    )


def _build_ambiguous_location_message(candidates: List[WaterPoint]) -> str:
    options = "\n".join(f"- {wp.name}" for wp in candidates[:5])
    extra = (
        f"\n...and {len(candidates) - 5} more."
        if len(candidates) > 5
        else ""
    )
    return (
        "Multiple campus water points match that location. "
        "Please resend with the exact water point name and issue:\n"
        f"{options}{extra}\n"
        "Format: <Exact Water Point Name> - <Issue description>"
    )


def _build_unknown_location_message() -> str:
    return (
        "We could not match that location to an active campus water point. "
        "Please check the campus location name and resend.\n"
        "Format: <Campus Location> - <Issue description>"
    )


def _extract_inbound_messages(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract inbound message objects from a Meta WhatsApp Cloud API webhook payload."""
    messages: List[Dict[str, Any]] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            for msg in value.get("messages") or []:
                if isinstance(msg, dict):
                    messages.append(msg)
    return messages


class WhatsAppService:
    def process_webhook_payload(
        self,
        db: Session,
        payload: Dict[str, Any],
        client: WhatsAppClientProtocol,
    ) -> Dict[str, int]:
        """
        Process all inbound WhatsApp messages in a Meta webhook event.

        Returns aggregate counters (without any PII or message content).
        """
        stats = {
            "processed": 0,
            "created": 0,
            "duplicate_webhooks": 0,
            "duplicate_active_reports": 0,
            "clarifications": 0,
            "ignored": 0,
        }

        messages = _extract_inbound_messages(payload)
        for msg in messages:
            stats["processed"] += 1
            message_id = (msg.get("id") or "").strip()
            sender_wa_id = (msg.get("from") or "").strip()
            msg_type = (msg.get("type") or "").strip().lower()

            if not message_id or not sender_wa_id:
                stats["ignored"] += 1
                continue

            # Idempotency guard: if this Meta message ID was already persisted, do nothing.
            existing_by_msg = report_repo.get_by_external_message_id(db, message_id)
            if existing_by_msg is not None:
                stats["duplicate_webhooks"] += 1
                logger.info("WhatsApp webhook retry ignored (report_id=%s)", existing_by_msg.id)
                continue

            if msg_type != "text":
                stats["clarifications"] += 1
                client.send_text_message(
                    sender_wa_id,
                    "Text messages only please. " + _build_format_help_message(),
                )
                continue

            body_text = ((msg.get("text") or {}).get("body") or "").strip()
            location_part, description_part = parse_whatsapp_report_text(body_text)

            if not location_part or not description_part:
                stats["clarifications"] += 1
                client.send_text_message(sender_wa_id, _build_format_help_message())
                continue

            if len(description_part) > 500:
                description_part = description_part[:500].strip()

            matched_wp, candidates = match_water_point(db, location_part)
            if matched_wp is None:
                stats["clarifications"] += 1
                if len(candidates) > 1:
                    client.send_text_message(
                        sender_wa_id,
                        _build_ambiguous_location_message(candidates),
                    )
                else:
                    client.send_text_message(
                        sender_wa_id,
                        _build_unknown_location_message(),
                    )
                continue

            try:
                created = report_service.create_issue_report(
                    db,
                    IssueReportCreate(
                        water_point_id=matched_wp.id,
                        description=description_part,
                    ),
                    source=ReportSource.WHATSAPP.value,
                    external_message_id=message_id,
                )
                stats["created"] += 1
                logger.info(
                    "WhatsApp report created (report_id=%s, water_point_id=%s)",
                    created.id,
                    matched_wp.id,
                )
                client.send_text_message(
                    sender_wa_id,
                    (
                        f"Thank you! Your report has been logged.\n"
                        f"Reference: Report #{created.id}\n"
                        f"Water Point: {matched_wp.name}\n"
                        f"Status: Reported Unavailable\n"
                        f"Facilities staff have been notified on the Campus WaterPoint Board."
                    ),
                )
            except HTTPException as exc:
                if exc.status_code == 409:
                    # Distinguish concurrent webhook retry from an existing active report
                    retry_existing = report_repo.get_by_external_message_id(db, message_id)
                    if retry_existing is not None:
                        stats["duplicate_webhooks"] += 1
                        continue

                    stats["duplicate_active_reports"] += 1
                    active_rep = report_repo.get_active_by_water_point(db, matched_wp.id)
                    ref_text = f" (Report #{active_rep.id})" if active_rep else ""
                    client.send_text_message(
                        sender_wa_id,
                        (
                            f"An active issue report{ref_text} is already logged for "
                            f"{matched_wp.name}. Facilities staff are already aware of it."
                        ),
                    )
                else:
                    stats["clarifications"] += 1
                    client.send_text_message(
                        sender_wa_id,
                        "We could not log your report right now. " + _build_format_help_message(),
                    )

        return stats


whatsapp_service = WhatsAppService()
