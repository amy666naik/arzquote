"""The API other systems connect to: a CRM, a website form, or WhatsApp Business.

    uvicorn arzquote.api:app --reload        then open http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import date, datetime
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import AfterValidator, BaseModel, Field

from . import __version__, store
from .business import current, every
from .env import load_env
from .extract_llm import Settings
from .models import Draft
from .pipeline import make_draft

load_env()
app = FastAPI(title="ArzQuote", version=__version__, description="Turns a buyer's message into a checked quote draft. "
                                                                 "Nothing is sent to a buyer from here.")


def api_key(x_api_key: str = Header(default="")) -> None:
    """Set ARZQUOTE_API_KEY to lock the API. Without it, the API is open and only suits a laptop."""
    expected = os.getenv("ARZQUOTE_API_KEY", "")
    if expected and not hmac.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "Wrong or missing X-API-Key")


def _known(key: str | None) -> str | None:
    if key is not None and key not in every():
        raise ValueError(f"choose from {', '.join(every())}")
    return key


class NewInquiry(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    sender: str = ""
    received: date | None = Field(None, description="Leave out to use today's date where the business is")
    business: Annotated[str | None, AfterValidator(_known)] = Field(None, description="A folder in data/. Leave out for the default")


class Approval(BaseModel):
    by: str = Field(min_length=1, description="Who is approving")
    reply: str | None = Field(None, description="The edited reply. Leave out to approve the draft as written")
    checked: bool = Field(False, description="True once the warnings have been looked at")
    manager: bool = Field(False, description="True if a manager is approving")


class Saved(BaseModel):
    id: int
    draft: Draft


@app.get("/health")
def health() -> dict:
    settings = Settings.from_env()
    return {"ok": True, "version": __version__, "reader": settings.model if settings else "rules", "businesses": every()}


@app.post("/inquiries", dependencies=[Depends(api_key)])
def create(body: NewInquiry) -> Saved:
    draft = make_draft(body.message, body.received, Settings.from_env(), business=body.business)
    return Saved(id=store.add(draft, "api", body.sender), draft=draft)


@app.get("/inquiries", dependencies=[Depends(api_key)])
def recent(limit: int = 50) -> list[dict]:
    keep = ("id", "created_at", "business", "channel", "sender", "language", "message", "status", "total", "decision", "decided_by")
    return [{k: row[k] for k in keep} for row in store.recent(min(limit, 200))]


@app.post("/inquiries/{inquiry_id}/approve", dependencies=[Depends(api_key)])
def approve(inquiry_id: int, body: Approval) -> dict:
    row = store.get(inquiry_id)
    if row is None:
        raise HTTPException(404, "There is no inquiry with that number.")
    reply = body.reply if body.reply is not None else Draft.model_validate_json(row["draft"]).reply
    try:
        done = store.approve(inquiry_id, reply, body.by, body.checked, body.manager)
    except store.NotAllowed as error:
        raise HTTPException(409, str(error)) from error
    return {"id": inquiry_id, "decision": done["decision"], "reply": done["reply"], "edited": bool(done["edited"])}


# --- WhatsApp Business (Cloud API webhooks) --------------------------------------------------------------------------

@app.get("/webhooks/whatsapp", response_class=PlainTextResponse)
def whatsapp_verify(request: Request) -> str:
    """Meta calls this once, when the webhook is set up."""
    query, token = request.query_params, os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    if token and query.get("hub.mode") == "subscribe" and hmac.compare_digest(query.get("hub.verify_token", "").encode(), token.encode()):
        return query.get("hub.challenge", "")
    raise HTTPException(403, "Verification failed")


@app.post("/webhooks/whatsapp")
async def whatsapp(request: Request, tasks: BackgroundTasks, x_hub_signature_256: str = Header(default="")) -> dict:
    """Draft a quote for each new text message. The signature proves that the call really came from Meta."""
    body, secret = await request.body(), os.getenv("WHATSAPP_APP_SECRET", "")
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(signature.encode(), x_hub_signature_256.encode()):
        raise HTTPException(403, "Bad signature")
    try:
        found = _text_messages(json.loads(body))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise HTTPException(400, "Unexpected payload") from error
    for message in found:                             # answer Meta first, then do the slow part
        tasks.add_task(_save_whatsapp, message)
    return {"received": len(found)}


def _text_messages(payload: dict) -> list[dict]:
    return [m for entry in payload.get("entry", []) for change in entry.get("changes", [])
            for m in change.get("value", {}).get("messages", []) if m.get("type") == "text"]


def _save_whatsapp(message: dict) -> None:
    if store.seen(message["id"]):                     # Meta delivers again if it is unsure we got it
        return
    received = datetime.fromtimestamp(int(message["timestamp"]), current().zone_time).date()
    draft = make_draft(message["text"]["body"][:4000], received, Settings.from_env())
    store.add(draft, "whatsapp", message["from"], message["id"])
