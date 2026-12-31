"""The desk: what a sales coordinator sees.    streamlit run app.py"""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote as url_quote
from uuid import uuid4

import streamlit as st

from arzquote import business, einvoice, roi, slip, store
from arzquote.env import load_env
from arzquote.extract_llm import Settings
from arzquote.models import Draft
from arzquote.pipeline import make_draft

load_env()
st.set_page_config(page_title="ArzQuote", page_icon=":material/request_quote:", layout="wide")
st.html(slip.CSS + """<style>
textarea{unicode-bidi:plaintext;text-align:start}
.block-container{padding-top:4.75rem}
.look{background:#FFE48F;color:#3D2E00;padding:.55rem .8rem;margin:0 0 .4rem;border-radius:3px}
.note{padding:.1rem 0 .5rem}
.sent{white-space:pre-wrap;unicode-bidi:plaintext;background:#fff;border:1px solid #C9D1CC;border-radius:3px;padding:.8rem;line-height:1.5}
</style>""")

HERE = Path(__file__).parent
DEMO = os.getenv("ARZQUOTE_DEMO") == "1"           # set by the page in demo/, which runs the desk in the visitor's browser
st.logo(HERE / "static" / "logo.svg", size="large")

STATUS = {
    "ready": "Ready for you to approve", "needs_buyer": "The buyer needs to answer something first",
    "needs_manager": "A manager has to approve this one", "check": "Check the yellow notes before you approve",
}
LANGUAGE = {"en": "English", "ar": "Arabic", "hi": "Hinglish or Urdu"}


@st.cache_resource
def model_reads() -> dict[str, int]:
    return {}


@st.cache_resource(show_spinner=False)
def warm_up() -> bool:
    """The first quote in a browser is slow. Do that work behind the loading screen, so the visitor's own first quote is quick."""
    import pandas  # noqa: F401
    import pyarrow  # noqa: F401
    for key in business.every():
        with business.use(key):
            draft = make_draft(next(iter(business.load(key).samples.values())), business=key)
            slip.render(draft, 0)
            einvoice.buyer_fields(draft.inquiry)
    store.recent(1)
    return True


def utc_day() -> str:
    return datetime.now(UTC).date().isoformat()


def model() -> Settings | None:
    """The model from .env, until today's share of calls is used up. Keeps a public demo inside a free tier."""
    settings, used = Settings.from_env(), model_reads().get(utc_day(), 0)
    return settings if settings and used < int(os.getenv("MODEL_READS_PER_DAY", "100")) else None


def session() -> str:
    return st.session_state.setdefault("session", uuid4().hex)


def choose_business() -> business.Business:
    """The example company being quoted for. The Desk and Business case pages share the choice."""
    keys = business.every()
    if DEMO:
        keys.sort(key=lambda k: k != "bengaluru-it")        # the demo opens with rupees and GST
    if st.session_state.get("business") not in keys:
        st.session_state.business = keys[0]
    key = st.selectbox("Example company", keys, index=keys.index(st.session_state.business), format_func=lambda k: business.load(k).label)
    if key != st.session_state.business:
        st.session_state.business = key
        for name in ("current", "last_choice", "message"):
            st.session_state.pop(name, None)
        st.rerun()
    return business.load(key)


def draft_now(message: str, use_model: bool) -> None:
    settings = model() if use_model else None
    if settings:
        model_reads()[utc_day()] = model_reads().get(utc_day(), 0) + 1
    draft = make_draft(message, settings=settings, business=st.session_state.business)
    st.session_state.current = store.add(draft, "desk", session())


def desk() -> None:
    left, right = st.columns([5, 7], gap="large")
    with left:
        st.header("Customer's message", anchor=False)
        shop = choose_business()
        choice = st.selectbox("Start from an example", list(shop.samples), index=None, placeholder="Pick an example, or paste a message below")
        if choice != st.session_state.get("last_choice"):
            st.session_state.last_choice = choice
            st.session_state.message = shop.samples.get(choice, "")
        message = st.text_area("Message", key="message", height=190, max_chars=4000, placeholder="Paste a WhatsApp message or email in English, Arabic or Hinglish")
        configured = Settings.from_env()
        use_model = False
        if configured:
            use_model = st.segmented_control("Read it with", ["Model", "Rules"], default="Model") == "Model"
        # Never greyed out: the box only hands its text over when it loses the cursor, so a grey button would swallow the first click.
        if st.button("Draft the quote", type="primary"):
            if message.strip():
                with st.spinner("Reading the message"):
                    draft_now(message, use_model)
            else:
                st.info("Paste a message first, or pick an example.")
        if DEMO:
            st.caption("This demo reads with simple rules, without an AI model. Clean messages work well, and messy ones can go wrong. The Accuracy page "
                       "shows how often.")
        elif not configured:
            st.caption("Reading with the rules baseline. It handles clean messages; add a model in .env for messy ones.")
        st.caption(f"{shop.called('en')} is made up, and so are its prices and buyers. "
                   + ("What you type stays in your browser." if DEMO else "Please don't paste real customer details here."))

    row = store.get(st.session_state.current) if st.session_state.get("current") else None
    if not row:
        with right:
            st.header("Quote", anchor=False)
            st.write("Pick an example and press **Draft the quote**. You'll see the priced slip, anything that needs a person, and a reply in the customer's language.")
        return
    draft = Draft.model_validate_json(row["draft"])
    with business.use(row["business"]):
        show_draft(row, draft, left, right)


def show_draft(row: dict, draft: Draft, left, right) -> None:
    with left:
        notes(draft)
    with right:
        if draft.status == "not_a_quote":
            st.header("Not a price request", anchor=False)
            st.write("Nobody is asking for a price here, so there is nothing to quote. Answer this one yourself.")
            return
        done = row["decision"] == "approved"
        st.header(f"Approved by {row['decided_by']}" if done else STATUS[draft.status], anchor=False)
        st.html(slip.render(draft, row["id"]))
        approval(row, draft, done)
        if business.current().einvoice == "uae":
            invoice_details(draft)


def notes(draft: Draft) -> None:
    st.header("What needs a person", anchor=False)
    levels = {"check": "Check", "manager": "Manager", "note": "Note"}
    for flag in sorted(draft.flags, key=lambda f: list(levels).index(f.level)):
        text = f"{levels[flag.level]}: {flag.text}"
        st.html(f'<div class="{"note" if flag.level == "note" else "look"}">{slip.escape(text)}</div>')
    if draft.questions:
        st.write(f"The reply asks the buyer {len(draft.questions)} question{'s' if len(draft.questions) > 1 else ''}.")
    if not draft.flags and not draft.questions:
        st.write("Nothing unusual. Read the reply once, then approve it.")
    st.caption(f"Read as {LANGUAGE[draft.inquiry.language]} by {draft.read_by} in {f'{draft.ms / 1000:.1f} seconds' if draft.ms >= 1000 else f'{max(draft.ms, 1)} ms'}.")
    if DEMO:
        st.caption("Did it read something wrong? [Tell me on GitHub](https://github.com/amy666naik/arzquote/issues/new?template=misread.yml). "
                   "The wrong ones are the most useful.")


def approval(row: dict, draft: Draft, done: bool) -> None:
    if done:
        st.html(f'<div class="sent">{slip.escape(row["reply"])}</div>')
        st.link_button("Open in WhatsApp", f"https://wa.me/?text={url_quote(row['reply'])}", icon=":material/open_in_new:")
        return
    reply = st.text_area("Reply to the buyer", value=draft.reply, height=340, key=f"reply_{row['id']}")
    levels = {f.level for f in draft.flags}
    checked = st.checkbox("I have checked the yellow notes", key=f"checked_{row['id']}") if "check" in levels else False
    manager = st.checkbox("I am a manager and I approve this", key=f"manager_{row['id']}") if "manager" in levels else False
    name, button = st.columns([3, 2], vertical_alignment="bottom")
    by = name.text_input("Your name", key="approver")
    if button.button("Approve reply", type="primary", width="stretch"):
        try:
            store.approve(row["id"], reply, by, checked, manager)
            st.rerun()
        except store.NotAllowed as problem:
            st.error(str(problem))


def invoice_details(draft: Draft) -> None:
    fields = einvoice.buyer_fields(draft.inquiry)
    ready = sum(bool(f.value) for f in fields)
    with st.expander(f"E-invoice details: {ready} of 9 ready"):
        st.write("A UAE e-invoice needs nine details about the buyer. This shows which ones the message already gives. "
                 "The numbers are from the Ministry of Finance list.")
        st.table([{"No.": str(f.number), "Field": f.name, "Value": f.value or "", "Where from": f.source} for f in fields])
        ask = einvoice.request(fields, draft.inquiry.language)
        if ask:
            st.text_area("Message asking for the rest", value=ask, height=170, key=f"ask_{st.session_state.current}")


def log() -> None:
    st.header("Log", anchor=False)
    shared = os.getenv("SHARED_LOG", "") == "1"
    rows = [r for r in store.recent() if shared or r["sender"] == session()]
    if not rows:
        st.write("No drafts yet. Draft a quote on the Desk page and it will show up here.")
        return
    approved = [r for r in rows if r["decision"] == "approved"]
    unedited = sum(not r["edited"] for r in approved)
    st.write(f"{len(rows)} drafts, {len(approved)} approved" + (f", {unedited} of them without an edit." if approved else "."))
    table = [{
        "No.": r["id"],
        "Company": business.load(r["business"]).label,
        "Status": "Approved" if r["decision"] == "approved" else "Waiting",
        "Message": r["message"].replace("\n", " "),
        "Language": LANGUAGE[r["language"]],
        "Total": business.load(r["business"]).cash(Decimal(r["total"])) if r["total"] else "",
        "Approved by": r["decided_by"] or "",
        "Edited": {1: "Yes", 0: "No"}.get(r["edited"], ""),
        "Created (local time)": datetime.fromisoformat(r["created_at"]).astimezone(business.load(r["business"]).zone_time).strftime("%Y-%m-%d %H:%M"),
    } for r in rows]
    st.dataframe(table, hide_index=True, column_config={"Message": st.column_config.TextColumn(width="large")})
    if DEMO:                                       # there is no server to download from; the table has its own CSV button
        return
    out = io.StringIO()
    writer = csv.DictWriter(out, table[0])
    writer.writeheader()
    writer.writerows({k: f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for k, v in line.items()} for line in table)
    st.download_button("Download as CSV", out.getvalue().encode("utf-8-sig"), "arzquote-log.csv", "text/csv")


def accuracy() -> None:
    st.header("How often it reads a message right", anchor=False)
    st.write("A message only counts when everything is right: every product and quantity, the place, the date, the payment terms and the reply language.")
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "evals" / "results").glob("*/*.json"))]
    readers = sorted({r["reader"] for r in saved}, key=lambda name: (name != "rules", name))
    sets = {"test": "Clean messages", "hard": "Messy messages"}
    for key in business.every():
        st.subheader(business.load(key).label, anchor=False)
        found = {(r["split"], r["reader"]): r for r in saved if r["business"] == key}
        st.table([{"": name, **{("Rules, no AI" if reader == "rules" else reader): cell(found.get((split, reader))) for reader in readers}}
                  for split, name in sets.items()])
    st.caption("Messy messages have typos, slang, changes of mind, mixed languages, Urdu script and tricks. All of them were written for this project, "
               "so real messages may score differently.")
    for r in sorted(saved, key=lambda r: (r["business"] != business.DEFAULT, r["reader"] != "rules")):
        if r["split"] in sets and r["mistakes"]:
            title = f"{business.load(r['business']).label}, {sets[r['split']].lower()}, {'rules' if r['reader'] == 'rules' else r['reader']}: {len(r['mistakes'])} wrong"
            with st.expander(title):
                st.table([{"Message": m["text"], "What went wrong": "; ".join(m["misses"]), "Warned staff": "Yes" if m["flagged"] else "No"} for m in r["mistakes"]])


def cell(result: dict | None) -> str:
    return f"{result['overall']['whole_message_right']} of {result['overall']['messages']}" if result else ""


def business_case() -> None:
    st.header("Business case", anchor=False)
    st.write("Every number here is an assumption about a made-up company. In a real project each one comes from the company.")
    left, right = st.columns([5, 7], gap="large")
    with left:
        shop = choose_business()
        code, start = shop.currency["code"], {k: float(v) for k, v in shop.case.items()}

        def ask(label: str, name: str, low: float, high: float, step: float) -> float:
            return st.number_input(label, low, high, start[name], step, "%.0f", key=f"{shop.key}_{name}")

        i = roi.Inputs(
            inquiries_per_day=ask("Price requests a day", "inquiries_per_day", 1.0, 2000.0, 5.0),
            days_per_month=ask("Working days a month", "days_per_month", 1.0, 31.0, 1.0),
            minutes_now=ask("Minutes per request today", "minutes_now", 0.0, 120.0, 1.0),
            minutes_with=ask("Minutes per request with ArzQuote", "minutes_with", 0.0, 120.0, 1.0),
            hourly_cost=ask(f"Cost of an hour of staff time ({code})", "hourly_cost", 1.0, 100_000.0, 1.0),
            setup_cost=ask(f"Set-up cost, once ({code})", "setup_cost", 0.0, 100_000_000.0, 1000.0),
            monthly_cost=ask(f"Running cost a month ({code})", "monthly_cost", 0.0, 10_000_000.0, 100.0),
            order_profit=ask(f"Profit on an average order ({code})", "order_profit", 1.0, 10_000_000.0, 50.0))
    full = roi.case(i)
    half = roi.case(roi.Inputs(**{**i.__dict__, "minutes_with": (i.minutes_now + i.minutes_with) / 2}))
    months = lambda r: f"{r.payback_months:.1f} months" if r.payback_months else "It doesn't"  # noqa: E731
    money = lambda x: shop.grouped(Decimal(str(round(x))), 0)  # noqa: E731
    with right:
        st.subheader("From time saved alone", anchor=False)
        st.table([{"": label, "As entered": a, "If only half the time is saved": b} for label, a, b in (
            ("Hours saved a month", f"{full.hours_saved:,.0f}", f"{half.hours_saved:,.0f}"),
            (f"Worth a month ({code})", money(full.saving), money(half.saving)),
            ("Pays for itself in", months(full), months(half)),
            (f"First year, after all costs ({code})", money(full.first_year), money(half.first_year)))])
        st.write(f"Faster replies may also win orders. {full.orders_to_cover:.1f} extra orders a week would cover the whole first-year cost, "
                 "even with no time saved. A pilot has to show whether that happens, so it is not counted above.")


if DEMO:
    warm_up()
st.navigation([st.Page(desk, title="Desk", icon=":material/chat:", default=True), st.Page(log, title="Log", icon=":material/list_alt:"),
               st.Page(accuracy, title="Accuracy", icon=":material/fact_check:"), st.Page(business_case, title="Business case", icon=":material/calculate:")],
              position="top").run()
