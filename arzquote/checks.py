"""What happens between reading a message and pricing it. Nothing a reader says is trusted until it passes here."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from rapidfuzz import fuzz

from . import extract_rules
from .catalog import families, get
from .models import Flag, Inquiry, QuoteLine, Totals
from .pricing import rules
from .text import for_checking, normalise, numbers_in, words_to_digits

MAX_QTY = 100_000


def check_reading(message: str, inquiry: Inquiry) -> tuple[Inquiry, list[Flag]]:
    """Drop anything the message does not back up, and tell staff what was dropped."""
    inquiry = inquiry.model_copy(deep=True)
    flags: list[Flag] = []
    written = numbers_in(message)
    for item in inquiry.items:
        if item.sku is None and len(item.candidates) == 1:       # one suggestion is an answer, not a choice
            item.sku, item.candidates = item.candidates[0], []
        name = get(item.sku).name["en"] if get(item.sku) else item.said
        if item.qty is None:
            continue
        if Decimal(str(item.qty)) not in written:
            flags.append(Flag(code="invented_qty", level="check",
                              text=f"The reader gave {item.qty:g} for {name}, but that number is not in the message. "
                                   "It has been removed. Check the message yourself."))
            item.qty = None
        elif not 0 < item.qty <= MAX_QTY:
            flags.append(Flag(code="odd_qty", level="check", text=f"{item.qty:g} is an unusual quantity for {name}."))
            item.qty = None
    if inquiry.trn:
        digits = re.sub(r"\D", "", inquiry.trn)
        if digits not in re.sub(r"[\s-]", "", normalise(message)):
            flags.append(Flag(code="invented_trn", level="check", text="The reader gave a TRN that is not in the message. "
                                                                      "It has been removed."))
            inquiry.trn = None
        elif not re.fullmatch(r"1\d{14}", digits):
            flags.append(Flag(code="bad_trn", level="note", text="The TRN should be 15 digits starting with 1. "
                                                                 "Ask the buyer to check it."))
            inquiry.trn = None
        else:
            inquiry.trn = digits
    if inquiry.company and fuzz.partial_ratio(normalise(inquiry.company), normalise(message)) < 85:
        flags.append(Flag(code="invented_company", level="note",
                          text="The reader gave a company name that is not in the message. It has been removed."))
        inquiry.company = None
    return inquiry, flags


def check_nothing_missed(message: str, received: date, inquiry: Inquiry) -> list[Flag]:
    """Every number in the message should end up somewhere. One that doesn't may be a line the reader skipped."""
    num = extract_rules.NUM
    text = words_to_digits(for_checking(message), inquiry.language)
    text = extract_rules.hide_other_numbers(re.sub(r"\b1\d{14}\b", " ", text))
    _, text = extract_rules.take_date(text, received)
    _, text = extract_rules.take_payment(text)
    text = re.sub(rf"{num} ?(?:x|by) ?{num}", " ", text)                                          # 60x60
    text = re.sub(rf"{num} ?(?:mm|cm|ملم|مم|سم|سانتي|سنتي|inch(?:es)?|انش|بوصه|\"|%)", " ", text)  # 18 mm, 90%
    text = re.sub(rf"\b(?:aed|dhs?) ?{num}|{num} ?(?:aed|dhs?|درهم)", " ", text)                   # a target price
    text = re.sub(r"\b[a-z]-?\d+\b", " ", text)                                                  # plot M-37
    used = {Decimal(str(i.qty)) for i in inquiry.items if i.qty is not None}
    if inquiry.payment and inquiry.payment != "cash":
        used.add(Decimal(inquiry.payment.split("_")[1]))
    if inquiry.needed_by:
        used.add(Decimal(inquiry.needed_by.day))
    for item in inquiry.items:                                   # "18 ltr" paint and "300" tray are sizes, not orders
        for product in [get(s) for s in (item.sku, *item.candidates) if get(s)]:
            used |= set(product.contains.values())
            used |= {Decimal(str(s)) for p in families()[product.family].products for s in p.sizes_mm}
    left = sorted({Decimal(n) for n in re.findall(rf"(?<![\w.]){num}(?!\w)", text)} - used)
    if not left:
        return []
    numbers = ", ".join(f"{n:f}" for n in left)
    return [Flag(code="unused_number", level="check",
                 text=f"The message also says {numbers}, which is not in this quote. Check that nothing was missed.")]


def check_place(message: str, inquiry: Inquiry) -> list[Flag]:
    """The delivery fee depends on the emirate, so compare the reader's answer with our own list of places, and fill it
    in from the list when the reader gave none."""
    listed, _ = extract_rules.take_place(normalise(message))
    if listed == inquiry.emirate:
        return []
    if inquiry.emirate is None:
        inquiry.emirate = listed
        return [Flag(code="place_filled", level="note", text=f"{listed} comes from our list of places. The reader gave none.")]
    if listed:
        return [Flag(code="place_differs", level="check",
                     text=f"The reader says {inquiry.emirate}, but our list of places says {listed}.")]
    return [Flag(code="place_guessed", level="note",
                 text=f"The reader worked out {inquiry.emirate} from a place that is not on our list.")]


def check_quote(inquiry: Inquiry, lines: list[QuoteLine], totals: Totals | None, ready_on: date | None) -> list[Flag]:
    """Business rules on the priced quote: stock, dates and who has to sign it off."""
    flags = []
    for line in lines:
        product = get(line.sku)
        if line.qty > product.stock:
            flags.append(Flag(code="low_stock", level="check",
                              text=f"Only {product.stock:,} of {line.name} in stock; the buyer wants {line.qty:,}."))
    seen = [line.sku for line in lines]
    for sku in sorted({s for s in seen if seen.count(s) > 1}):
        flags.append(Flag(code="twice", level="note", text=f"{get(sku).name['en']} appears twice. Is that one order or two?"))
    if inquiry.needed_by and ready_on and inquiry.needed_by < ready_on:
        flags.append(Flag(code="late", level="note",
                          text=f"The buyer wants it by {inquiry.needed_by:%d %b}. The earliest we can do is "
                               f"{ready_on:%d %b}, and the reply says so."))
    limit = Decimal(rules()["manager_approval"]["goods_from"])
    if totals and totals.goods >= limit:
        flags.append(Flag(code="large_order", level="manager", text=f"Goods are over AED {limit:,.0f}."))
    if inquiry.payment and inquiry.payment != "cash":
        kind, days = inquiry.payment.split("_")
        flags.append(Flag(code="credit", level="manager",
                          text=f"The buyer wants {days} days {'post-dated cheque' if kind == 'pdc' else 'credit'}."))
    return flags
