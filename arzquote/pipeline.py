"""Message in, draft out: read, check, price, ask, write. A person approves the result."""

from __future__ import annotations

import time
from datetime import date, timedelta
from decimal import Decimal

import httpx

from . import extract_llm, extract_rules, pricing, reply
from .business import current, use
from .catalog import families, get, to_selling_units
from .checks import check_nothing_missed, check_place, check_quote, check_reading
from .models import Draft, Flag, Inquiry, Option, Question


def make_draft(message: str, received: date | None = None, settings: extract_llm.Settings | None = None,
               client: httpx.Client | None = None, use_cache: bool = False, business: str | None = None) -> Draft:
    """Pass LLM settings to read with a model; leave them out to use the rules reader. business is a folder in data/."""
    with use(business) as b:
        return _make_draft(message, received or b.today(), settings, client, use_cache)


def _make_draft(message: str, received: date, settings: extract_llm.Settings | None, client: httpx.Client | None,
                use_cache: bool) -> Draft:
    start = time.perf_counter()
    flags: list[Flag] = []
    reading: extract_llm.Reading | None = None
    read_by = "rules"
    if settings:
        try:
            reading = extract_llm.read(message, received, settings, client, use_cache)
            inquiry, read_by = reading.inquiry, settings.model
        except extract_llm.LLMError as error:
            inquiry = extract_rules.read(message, received)
            read_by = "rules (model unavailable)"
            flags.append(Flag(code="fallback", level="note", text=f"{error}. The rules reader was used instead."))
    else:
        inquiry = extract_rules.read(message, received)
    inquiry, found = check_reading(message, inquiry)
    if inquiry.intent == "quote":
        found += check_nothing_missed(message, received, inquiry) + check_place(message, inquiry)
    draft = build(message, received, inquiry, flags + found, read_by)
    draft.ms = round((time.perf_counter() - start) * 1000)
    if reading:
        draft.tokens_in, draft.tokens_out, draft.cached = reading.tokens_in, reading.tokens_out, reading.cached
        draft.ms = max(draft.ms, reading.ms)             # a cached answer keeps the time the model really took
    return draft


def build(message: str, received: date, inquiry: Inquiry, flags: list[Flag], read_by: str) -> Draft:
    """Price a checked inquiry and decide what still has to be asked."""
    if inquiry.intent == "other" or not inquiry.items:
        return Draft(business=current().key, received=received, message=message, read_by=read_by, inquiry=inquiry, status="not_a_quote", flags=flags)

    lang = inquiry.language
    t = reply.T[lang]
    units = reply.UNIT_NAMES[lang]
    priced, not_stocked, questions = [], [], []
    for item in inquiry.items:
        product = get(item.sku)
        if product is None and item.candidates:
            options = [get(s) for s in item.candidates]
            same_family = len({p.family for p in options}) == 1
            words = families()[options[0].family].question if same_family else {}
            questions.append(Question(code="which", text=words.get(lang) or words.get("en") or t["q_which"],
                                      options=[Option(sku=p.sku, name=p.title(lang), unit=p.unit, price=p.price) for p in options]))
            if item.qty is None:
                questions.append(Question(code="qty", text=t["q_qty_any"]))
        elif product is None:
            not_stocked.append(item.said)
            flags = flags + [Flag(code="not_stocked", level="check", text=f"Not in the catalogue: {item.said}. Can you source "
                                                                          "it or offer something else before saying no?")]
        elif item.qty is None:
            questions.append(Question(code="qty", text=t["q_qty"].format(name=product.title(lang), unit=units[product.unit]),
                                      options=[Option(sku=product.sku, name=product.title(lang), unit=product.unit, price=product.price)]))
        else:
            qty = to_selling_units(product, Decimal(str(item.qty)), item.unit)
            if qty is None:
                questions.append(Question(code="unit", text=t["q_unit"].format(name=product.title(lang), unit=units[product.unit])))
                continue
            converted = f"{item.qty:g} {units[item.unit]}" if item.unit and qty != item.qty else None
            priced.append((product, qty, converted))

    lines = pricing.price_lines(priced, lang)
    totals = pricing.totals(lines, inquiry.zone, inquiry.pickup) if lines else None
    ready_on = received + timedelta(days=max(p.lead_days for p, _, _ in priced)) if priced else None
    if (lines or questions) and not inquiry.zone and not inquiry.pickup:
        questions.append(Question(code="place", text=reply.ask_place(lang)))
    flags = flags + check_quote(inquiry, lines, totals, ready_on)

    levels = {f.level for f in flags}
    status = ("check" if "check" in levels else "needs_buyer" if questions else
              "needs_manager" if "manager" in levels else "ready")
    draft = Draft(business=current().key, received=received, message=message, read_by=read_by, inquiry=inquiry, status=status, lines=lines,
                  totals=totals, not_stocked=not_stocked, questions=questions, flags=flags, ready_on=ready_on,
                  valid_until=received + timedelta(days=pricing.rules()["validity_days"]))
    draft.reply = reply.write(draft)
    return draft
