"""
Automated integration & unit tests for the Meta WhatsApp Cloud API reporting feature.

All outbound Meta Graph API calls are mocked; no real Meta credentials are required.
"""
import hashlib
import hmac
import json
import logging
from typing import List, Tuple
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.main import app
from app.models.report import IssueReport, ReportSource
from app.models.water_point import WaterPoint
from app.services.whatsapp_service import MetaWhatsAppClient, get_whatsapp_client

TEST_VERIFY_TOKEN = "test-whatsapp-verify-token"
TEST_APP_SECRET = "test-meta-app-secret-for-hmac-256"
TEST_ACCESS_TOKEN = "test-meta-access-token"
TEST_PHONE_NUMBER_ID = "109876543210"
TEST_STUDENT_WA_ID = "919876543210"


class FakeWhatsAppClient:
    """In-memory mock of MetaWhatsAppClient capturing outbound replies."""

    def __init__(self) -> None:
        self.sent_messages: List[Tuple[str, str]] = []

    def send_text_message(self, recipient_wa_id: str, body: str) -> bool:
        self.sent_messages.append((recipient_wa_id, body))
        return True


def _sign_payload(raw_body: bytes, secret: str = TEST_APP_SECRET) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _build_text_webhook_payload(
    message_id: str,
    text_body: str,
    sender_wa_id: str = TEST_STUDENT_WA_ID,
) -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15550001111",
                                "phone_number_id": TEST_PHONE_NUMBER_ID,
                            },
                            "messages": [
                                {
                                    "from": sender_wa_id,
                                    "id": message_id,
                                    "timestamp": "1733140000",
                                    "type": "text",
                                    "text": {"body": text_body},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


@pytest.fixture
def whatsapp_enabled(monkeypatch):
    """Enable WhatsApp integration with mock credentials and inject FakeWhatsAppClient."""
    monkeypatch.setattr(settings, "WHATSAPP_ENABLED", True)
    monkeypatch.setattr(settings, "WHATSAPP_VERIFY_TOKEN", TEST_VERIFY_TOKEN)
    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", TEST_APP_SECRET)
    monkeypatch.setattr(settings, "WHATSAPP_ACCESS_TOKEN", TEST_ACCESS_TOKEN)
    monkeypatch.setattr(settings, "WHATSAPP_PHONE_NUMBER_ID", TEST_PHONE_NUMBER_ID)

    fake_client = FakeWhatsAppClient()
    app.dependency_overrides[get_whatsapp_client] = lambda: fake_client
    try:
        yield fake_client
    finally:
        app.dependency_overrides.pop(get_whatsapp_client, None)


def test_whatsapp_endpoints_disabled_by_default(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_ENABLED", False)

    get_res = client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": TEST_VERIFY_TOKEN,
            "hub.challenge": "12345",
        },
    )
    assert get_res.status_code == 503

    post_res = client.post("/api/webhooks/whatsapp", json={"entry": []})
    assert post_res.status_code == 503


def test_whatsapp_get_webhook_verification_handshake(client: TestClient, whatsapp_enabled):
    # Valid verification returns exact challenge as plain text
    ok_res = client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": TEST_VERIFY_TOKEN,
            "hub.challenge": "challenge-token-98765",
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.text == "challenge-token-98765"

    # Invalid verify token -> 403
    bad_token_res = client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "challenge-token-98765",
        },
    )
    assert bad_token_res.status_code == 403

    # Wrong hub.mode -> 403
    bad_mode_res = client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "unsubscribe",
            "hub.verify_token": TEST_VERIFY_TOKEN,
            "hub.challenge": "challenge-token-98765",
        },
    )
    assert bad_mode_res.status_code == 403


def test_whatsapp_post_rejects_missing_or_invalid_hmac_signature(
    client: TestClient,
    whatsapp_enabled,
):
    payload = _build_text_webhook_payload("wamid.sig.1", "Block 1 Floor 1 - No water")
    raw = json.dumps(payload).encode("utf-8")

    # Missing signature -> 403
    res_missing = client.post(
        "/api/webhooks/whatsapp",
        content=raw,
        headers={"Content-Type": "application/json"},
    )
    assert res_missing.status_code == 403

    # Invalid signature -> 403
    res_bad = client.post(
        "/api/webhooks/whatsapp",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": "sha256=deadbeef",
        },
    )
    assert res_bad.status_code == 403


def test_whatsapp_report_creation_deduplication_and_privacy(
    client: TestClient,
    db: Session,
    staff_auth: dict,
    whatsapp_enabled: FakeWhatsAppClient,
    caplog,
):
    wp1 = WaterPoint(
        name="Central Block 1st Floor",
        location="Near Room 105",
        building="Central Block",
        is_active=True,
    )
    wp2 = WaterPoint(
        name="Sports Complex Ground Floor",
        location="Main Court Entrance",
        building="Sports Complex",
        is_active=True,
    )
    db.add_all([wp1, wp2])
    db.commit()
    db.refresh(wp1)
    db.refresh(wp2)

    private_msg = "Central Block 1st Floor - Dispenser tap is leaking continuously"
    payload = _build_text_webhook_payload("wamid.HBgM1001", private_msg)
    raw = json.dumps(payload).encode("utf-8")
    sig = _sign_payload(raw)

    with caplog.at_level(logging.INFO):
        res = client.post(
            "/api/webhooks/whatsapp",
            content=raw,
            headers={
                "Content-Type": "application/json",
                "X-Hub-Signature-256": sig,
            },
        )

    assert res.status_code == 200
    assert res.json()["created"] == 1

    # Verify report persisted in PostgreSQL with source='whatsapp' and external_message_id
    reports = db.query(IssueReport).all()
    assert len(reports) == 1
    created = reports[0]
    assert created.water_point_id == wp1.id
    assert created.source == ReportSource.WHATSAPP.value
    assert created.external_message_id == "wamid.HBgM1001"
    assert created.description == "Dispenser tap is leaking continuously"

    # Verify confirmation reply includes report reference
    assert len(whatsapp_enabled.sent_messages) == 1
    recipient, reply_text = whatsapp_enabled.sent_messages[0]
    assert recipient == TEST_STUDENT_WA_ID
    assert f"Report #{created.id}" in reply_text
    assert wp1.name in reply_text

    # Privacy check: raw phone number and private message text must NOT appear in logs
    combined_logs = "\n".join(record.getMessage() for record in caplog.records)
    assert TEST_STUDENT_WA_ID not in combined_logs
    assert "Dispenser tap is leaking continuously" not in combined_logs

    # Website report on wp2 has source='web' and both appear on staff dashboard API
    web_res = client.post(
        "/api/reports",
        json={"water_point_id": wp2.id, "description": "No cold water"},
    )
    assert web_res.status_code == 201
    assert web_res.json()["source"] == "web"

    staff_res = client.get("/api/staff/reports", headers=staff_auth["headers"])
    assert staff_res.status_code == 200
    sources_by_wp = {r["water_point_id"]: r["source"] for r in staff_res.json()}
    assert sources_by_wp[wp1.id] == "whatsapp"
    assert sources_by_wp[wp2.id] == "web"

    # Webhook retry with same Meta message ID must NOT create duplicate report or duplicate reply
    retry_res = client.post(
        "/api/webhooks/whatsapp",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": sig,
        },
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["duplicate_webhooks"] == 1
    assert db.query(IssueReport).filter(IssueReport.water_point_id == wp1.id).count() == 1
    assert len(whatsapp_enabled.sent_messages) == 1

    # New WhatsApp message for same already-reported water point -> no duplicate active report, polite reply
    dup_active_payload = _build_text_webhook_payload(
        "wamid.HBgM1002",
        "Central Block 1st Floor - Still no water",
    )
    raw_dup = json.dumps(dup_active_payload).encode("utf-8")
    dup_res = client.post(
        "/api/webhooks/whatsapp",
        content=raw_dup,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": _sign_payload(raw_dup),
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["duplicate_active_reports"] == 1
    assert db.query(IssueReport).filter(IssueReport.water_point_id == wp1.id).count() == 1
    assert len(whatsapp_enabled.sent_messages) == 2
    assert f"Report #{created.id}" in whatsapp_enabled.sent_messages[1][1]


def test_whatsapp_ambiguous_or_incomplete_messages_ask_for_clarification(
    client: TestClient,
    db: Session,
    whatsapp_enabled: FakeWhatsAppClient,
):
    wp_a = WaterPoint(
        name="Central Block 1st Floor",
        location="Near Room 101",
        building="Central Block",
        is_active=True,
    )
    wp_b = WaterPoint(
        name="Central Block 2nd Floor",
        location="Near Room 201",
        building="Central Block",
        is_active=True,
    )
    db.add_all([wp_a, wp_b])
    db.commit()

    # 1. Ambiguous location ("Central Block") -> must NEVER guess; asks for clarification
    ambig_payload = _build_text_webhook_payload(
        "wamid.ambig.1",
        "Central Block - No water dispensing",
    )
    raw_ambig = json.dumps(ambig_payload).encode("utf-8")
    res_ambig = client.post(
        "/api/webhooks/whatsapp",
        content=raw_ambig,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": _sign_payload(raw_ambig),
        },
    )
    assert res_ambig.status_code == 200
    assert res_ambig.json()["clarifications"] == 1
    assert db.query(IssueReport).count() == 0
    assert "Multiple campus water points match" in whatsapp_enabled.sent_messages[0][1]
    assert "Central Block 1st Floor" in whatsapp_enabled.sent_messages[0][1]
    assert "Central Block 2nd Floor" in whatsapp_enabled.sent_messages[0][1]

    # 2. Missing issue description -> asks for clarification
    missing_desc_payload = _build_text_webhook_payload(
        "wamid.missing.1",
        "Central Block 1st Floor",
    )
    raw_missing = json.dumps(missing_desc_payload).encode("utf-8")
    res_missing = client.post(
        "/api/webhooks/whatsapp",
        content=raw_missing,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": _sign_payload(raw_missing),
        },
    )
    assert res_missing.status_code == 200
    assert res_missing.json()["clarifications"] == 1
    assert db.query(IssueReport).count() == 0
    assert "Format:" in whatsapp_enabled.sent_messages[1][1]

    # 3. Unknown location -> asks for clarification
    unknown_payload = _build_text_webhook_payload(
        "wamid.unknown.1",
        "Nonexistent Annex - Broken tap",
    )
    raw_unknown = json.dumps(unknown_payload).encode("utf-8")
    res_unknown = client.post(
        "/api/webhooks/whatsapp",
        content=raw_unknown,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": _sign_payload(raw_unknown),
        },
    )
    assert res_unknown.status_code == 200
    assert res_unknown.json()["clarifications"] == 1
    assert db.query(IssueReport).count() == 0
    assert "could not match" in whatsapp_enabled.sent_messages[2][1]


def test_meta_whatsapp_client_outbound_request_mocked(caplog):
    """Verify MetaWhatsAppClient formats Graph API POST correctly without logging PII."""
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    client = MetaWhatsAppClient(
        access_token=TEST_ACCESS_TOKEN,
        phone_number_id=TEST_PHONE_NUMBER_ID,
        api_version="v21.0",
    )

    with patch("urllib.request.urlopen", return_value=mock_resp) as mock_urlopen:
        with caplog.at_level(logging.INFO):
            ok = client.send_text_message(TEST_STUDENT_WA_ID, "Reference: Report #42")

    assert ok is True
    mock_urlopen.assert_called_once()
    req = mock_urlopen.call_args[0][0]
    assert req.full_url == f"https://graph.facebook.com/v21.0/{TEST_PHONE_NUMBER_ID}/messages"
    assert req.headers["Authorization"] == f"Bearer {TEST_ACCESS_TOKEN}"
    sent_json = json.loads(req.data.decode("utf-8"))
    assert sent_json["messaging_product"] == "whatsapp"
    assert sent_json["to"] == TEST_STUDENT_WA_ID
    assert sent_json["text"]["body"] == "Reference: Report #42"

    combined_logs = "\n".join(record.getMessage() for record in caplog.records)
    assert TEST_STUDENT_WA_ID not in combined_logs
    assert "Report #42" not in combined_logs
