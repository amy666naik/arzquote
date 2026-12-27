"""The inquiry log: a small CRM table in SQLite. Every draft is saved, and a person's decision is saved with it."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from .env import ROOT
from .models import Draft

SCHEMA = """CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, business TEXT NOT NULL, channel TEXT NOT NULL, sender TEXT NOT NULL,
    language TEXT NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL, total TEXT, draft TEXT NOT NULL,
    decision TEXT NOT NULL DEFAULT 'waiting', reply TEXT, edited INTEGER, decided_by TEXT, decided_at TEXT,
    source_id TEXT UNIQUE)"""


class NotAllowed(ValueError):
    """The draft can't be approved as it stands."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _db() -> sqlite3.Connection:
    path = Path(os.getenv("ARZQUOTE_DB") or ROOT / "var" / "arzquote.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute(SCHEMA)
    return db


def add(draft: Draft, channel: str = "desk", sender: str = "", source_id: str | None = None) -> int:
    """Save a draft. source_id is the channel's own message id, so a message delivered twice is saved once."""
    with closing(_db()) as db, db:
        db.execute(
            "INSERT OR IGNORE INTO inquiries (created_at, business, channel, sender, language, message, status, total, draft, "
            "source_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (_now(), draft.business, channel, sender, draft.inquiry.language, draft.message, draft.status,
             str(draft.totals.total) if draft.totals else None, draft.model_dump_json(), source_id))
        if source_id:
            return db.execute("SELECT id FROM inquiries WHERE source_id = ?", (source_id,)).fetchone()["id"]
        return db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]


def seen(source_id: str) -> bool:
    with closing(_db()) as db:
        return db.execute("SELECT 1 FROM inquiries WHERE source_id = ?", (source_id,)).fetchone() is not None


def get(inquiry_id: int) -> dict | None:
    with closing(_db()) as db:
        row = db.execute("SELECT * FROM inquiries WHERE id = ?", (inquiry_id,)).fetchone()
    return dict(row) if row else None


def approve(inquiry_id: int, reply: str, by: str, checked: bool = False, manager: bool = False) -> dict:
    """Save the approved reply. Nothing is sent from here; sending is the next system's job."""
    row = get(inquiry_id)
    if row is None:
        raise NotAllowed("There is no inquiry with that number.")
    if row["decision"] != "waiting":
        raise NotAllowed("This inquiry has already been decided.")
    if not by.strip():
        raise NotAllowed("Say who is approving it.")
    draft = Draft.model_validate_json(row["draft"])
    edited = reply.strip() != draft.reply.strip()
    if draft.status == "not_a_quote":
        raise NotAllowed("This message is not a price request.")
    if any(f.level == "check" for f in draft.flags) and not checked:
        raise NotAllowed("Look at the warnings first, then confirm that you have checked them.")
    if any(f.level == "manager" for f in draft.flags) and not manager:
        raise NotAllowed("A manager has to approve this one.")
    with closing(_db()) as db, db:
        done = db.execute("UPDATE inquiries SET decision='approved', reply=?, edited=?, decided_by=?, decided_at=? "
                          "WHERE id=? AND decision='waiting'", (reply, int(edited), by.strip(), _now(), inquiry_id))
        if not done.rowcount:                         # two people pressed Approve at the same moment
            raise NotAllowed("This inquiry has already been decided.")
    return get(inquiry_id)


def recent(limit: int = 200) -> list[dict]:
    with closing(_db()) as db:
        return [dict(r) for r in db.execute("SELECT * FROM inquiries ORDER BY id DESC LIMIT ?", (limit,))]
