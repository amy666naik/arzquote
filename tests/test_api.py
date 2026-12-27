import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from arzquote import store
from arzquote.api import app

client = TestClient(app)
SECRET = "test-secret"


def new(message, **extra):
    return client.post("/inquiries", json={"message": message, "received": "2027-01-11", **extra}).json()


def test_draft_then_approve():
    saved = new("100 bags OPC cement, Dubai", sender="Yard 5")
    assert saved["draft"]["totals"]["total"] == "1680.00"
    done = client.post(f"/inquiries/{saved['id']}/approve", json={"by": "Sana"}).json()
    assert done["decision"] == "approved" and done["edited"] is False
    assert client.post(f"/inquiries/{saved['id']}/approve", json={"by": "Sana"}).status_code == 409


def test_credit_needs_a_manager_and_warnings_need_a_tick():
    credit = new("100 bags OPC cement, Dubai, 30 days credit")["id"]
    assert client.post(f"/inquiries/{credit}/approve", json={"by": "Sana"}).status_code == 409
    assert client.post(f"/inquiries/{credit}/approve", json={"by": "Omar", "manager": True}).status_code == 200
    unusual = new("25 door handles and 100 bags OPC cement, Dubai")["id"]
    assert client.post(f"/inquiries/{unusual}/approve", json={"by": "Sana"}).status_code == 409
    assert client.post(f"/inquiries/{unusual}/approve", json={"by": "Sana", "checked": True}).status_code == 200


def test_the_api_never_shows_our_cost():
    assert "cost" not in json.dumps(new("100 bags OPC cement, Dubai"))


def test_api_key(monkeypatch):
    monkeypatch.setenv("ARZQUOTE_API_KEY", "s3cret")
    assert client.get("/inquiries").status_code == 401
    assert client.get("/inquiries", headers={"X-API-Key": "s3cret"}).status_code == 200


def whatsapp(text, message_id="wamid.1", secret=SECRET):
    """The payload shape from Meta's Cloud API documentation."""
    body = json.dumps({"object": "whatsapp_business_account", "entry": [{"id": "1", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp", "metadata": {"display_phone_number": "1", "phone_number_id": "1"},
        "contacts": [{"profile": {"name": "Buyer"}, "wa_id": "971500000000"}],
        "messages": [{"from": "971500000000", "id": message_id, "timestamp": "1799611200", "type": "text", "text": {"body": text}}]}}]}]}).encode()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": signature})


def test_whatsapp_message_becomes_a_waiting_draft(monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", SECRET)
    assert whatsapp("كم سعر 300 كيس اسمنت عادي توصيل الشارقة").json() == {"received": 1}
    whatsapp("كم سعر 300 كيس اسمنت عادي توصيل الشارقة")                  # delivered twice
    rows = store.recent()
    assert len(rows) == 1 and rows[0]["channel"] == "whatsapp" and rows[0]["decision"] == "waiting"


@pytest.mark.parametrize("configured", [True, False])
def test_unsigned_whatsapp_calls_are_refused(monkeypatch, configured):
    if configured:
        monkeypatch.setenv("WHATSAPP_APP_SECRET", SECRET)
    assert whatsapp("100 bags cement", secret="wrong").status_code == 403
    assert store.recent() == []


def test_whatsapp_setup_handshake(monkeypatch):
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "abc")
    query = {"hub.mode": "subscribe", "hub.challenge": "42"}
    assert client.get("/webhooks/whatsapp", params={**query, "hub.verify_token": "abc"}).text == "42"
    assert client.get("/webhooks/whatsapp", params={**query, "hub.verify_token": "no"}).status_code == 403
