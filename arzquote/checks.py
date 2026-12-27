"""What happens between reading a message and pricing it. Nothing a reader says is trusted until it passes here."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from rapidfuzz import fuzz

from . import extract_rules
from .business import current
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
        name = get(item.sku).title() if get(item.sku) else item.said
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
    if inquiry.tax_id:
        tax = current().tax
        given = re.sub(r"[^a-z0-9]", "", normalise(inquiry.tax_id))
        if given not in re.sub(r"[\s-]", "", normalise(message)):
            flags.append(Flag(code="invented_tax_id", level="check", text=f"The reader gave a {tax['id_name']} that is not in the "
                                                                          "message. It has been removed."))
            inquiry.tax_id = None
        elif not re.fullmatch(tax["id_pattern"], given):
            flags.append(Flag(code="bad_tax_id", level="note", text=f"The {tax['id_name']} should be {tax['id_hint']}. "
                                                                    "Ask the buyer to check it."))
            inquiry.tax_id = None
        else:
            inquiry.tax_id = given.upper()
    if inquiry.company and fuzz.partial_ratio(normalise(inquiry.company), normalise(message)) < 85:
        flags.append(Flag(code="invented_company", level="note",
                          text="The reader gave a company name that is not in the message. It has been removed."))
        inquiry.company = None
    return inquiry, flags


def check_nothing_missed(message: str, received: date, inquiry: Inquiry) -> list[Flag]:
    """Every number in the message should end up somewhere. One that doesn't may be a line the reader skipped."""
    num = extract_rules.NUM
    text = words_to_digits(for_checking(message), inquiry.language)
    _, text = extract_rules.take_tax_id(text)
    text = extract_rules.hide_other_numbers(text)
    _, text = extract_rules.take_date(text, received)
    _, text = extract_rules.take_payment(text)
    text = re.sub(rf"{num} ?(?:x|by) ?{num}", " ", text)                                          # 60x60
    text = re.sub(rf"{num} ?(?:mm|cm|ملم|مم|سم|سانتي|سنتي|inch(?:es)?|انش|بوصه|\"|%)", " ", text)  # 18 mm, 90%
    money = "|".join(current().currency["words"])
    text = re.sub(rf"(?<!\w)(?:{money})\.? ?{num}|{num} ?(?:{money})(?!\w)", " ", text)              # a target price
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
            used |= {Decimal(n) for word in product.words for n in re.findall(r"\d+", word)}         # "512 gb"
    left = sorted({Decimal(n) for n in re.findall(rf"(?<![\w.]){num}(?!\w)", text)} - used)
    if not left:
        return []
    numbers = ", ".join(f"{n:f}" for n in left)
    return [Flag(code="unused_number", level="check",
                 text=f"The message also says {numbers}, which is not in this quote. Check that nothing was missed.")]


def check_place(message: str, inquiry: Inquiry) -> list[Flag]:
    """The delivery fee depends on the place, so compare the reader's answer with our own list of places, and fill it
    in from the list when the reader gave none."""
    listed, _ = extract_rules.take_place(normalise(message))
    if listed == inquiry.zone:
        return []
    if inquiry.zone is None:
        inquiry.zone = listed
        return [Flag(code="place_filled", level="note", text=f"{listed} comes from our list of places. The reader gave none.")]
    if listed:
        return [Flag(code="place_differs", level="check",
                     text=f"The reader says {inquiry.zone}, but our list of places says {listed}.")]
    return [Flag(code="place_guessed", level="note",
                 text=f"The reader worked out {inquiry.zone} from a place that is not on our list.")]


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
        flags.append(Flag(code="twice", level="note", text=f"{get(sku).title()} appears twice. Is that one order or two?"))
    if inquiry.needed_by and ready_on and inquiry.needed_by < ready_on:
        flags.append(Flag(code="late", level="note",
                          text=f"The buyer wants it by {inquiry.needed_by:%d %b}. The earliest we can do is "
                               f"{ready_on:%d %b}, and the reply says so."))
    limit = Decimal(rules()["manager_approval"]["goods_from"])
    if totals and totals.goods >= limit:
        flags.append(Flag(code="large_order", level="manager", text=f"Goods are over {current().cash(limit, decimals=0)}."))
    if inquiry.payment and inquiry.payment != "cash":
        kind, days = inquiry.payment.split("_")
        flags.append(Flag(code="credit", level="manager",
                          text=f"The buyer wants {days} days {'post-dated cheque' if kind == 'pdc' else 'credit'}."))
    return flags
