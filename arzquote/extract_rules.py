"""The baseline reader: word lists and patterns, no model. It is free, instant and easy to check, and it takes
over when the LLM is switched off or fails."""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal

from .business import current
from .catalog import Family, Product, find_family, pick, places
from .models import Inquiry, ItemAsk
from .text import UNIT_OF, UNIT_WORDS, detect_language, has_word, normalise, words_to_digits

NUM = r"\d+(?:\.\d+)?"
CUT = " | "                                         # what we leave where we took something out

STOPWORDS = set("""
a an the and or for of to in at on by is are am be we i you u ur your our my me us it this that these those with from as
any some all each per can could would will shall may do does did have has had need needs needed want wants require
required requirement looking like get give send share provide quote quotation rfq price prices pricing rate rates cost
offer best kindly please pls plz hi hello hey dear sir madam team good morning afternoon evening thanks thank regards
asap urgent urgently delivery deliver delivered site project location payment cash credit also more only just below
following above total about around approx available stock order qty quantity type size color colour brand new same not no
yes ok okay immediate immediately if possible items item material materials supply purchase dept department what whats
bhai bhaiya sahab ji salam namaste chahiye chaiye hai hain ka ke ki ko kya kitna kitne mein se pe par wala wale wali tak
bhejo bhej bhejna dena dijiye karo kar kardo lena bhi abhi jaldi milega mil jayega hoga raha rahe hu hoon hum main mujhe
humko hamko apna apne yeh ye wo woh jo wahi nahi saath sath daam bata batao tha the liya
السلام عليكم مرحبا هلا اخي اخوي الغالي صباح مساء الخير كم سعر السعر اسعار عرض بعرض ابغي ابي بغيت اريد محتاج محتاجين
نحتاج مطلوب الرجاء ممكن لو سمحت تزويدنا عندكم عندك هل في من الي علي مع هذا هذه لموقع الموقع موقع توصيل التوصيل
التسليم تسليم الدفع شكرا يوم نوع مقاس لون الكميه كميه عدد قبل بعد و
""".split())

MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
WEEKDAYS = {
    0: ("monday", "mon", "somvar", "somwar", "الاثنين"), 1: ("tuesday", "tue", "mangalvar", "mangalwar", "الثلاثاء"),
    2: ("wednesday", "wed", "budhvar", "budhwar", "الاربعاء"),
    3: ("thursday", "thu", "thurs", "guruvar", "guruwar", "jumeraat", "الخميس"),
    4: ("friday", "fri", "shukravar", "shukrawar", "juma", "الجمعه"),
    5: ("saturday", "sat", "shanivar", "shaniwar", "السبت"), 6: ("sunday", "sun", "itvar", "ravivar", "الاحد"),
}
TWO_DAYS = r"day after tomorrow|parson?|بعد بكره|بعد غد"
ONE_DAY = (r"tomorrow|tmrw|tmw|بكره|باكر|غدا|kal (?:tak|ko|chahiye|subah|shaam|sham|dopahar|morning|evening|delivery"
           r"|bhej\w*)")
SAME_DAY = r"today|tonight|aaj|اليوم"

DAYS = r"(?:days?|din|يوم)"
CREDIT = r"credit|كريدت|اجل|دين"
CHEQUE = r"pdc|post ?dated cheque|cheque|check|شيك(?: موجل)?"
CASH = r"(?:payment )?(?:cash on delivery|cash payment|cash|cod|naqad|naqd)|(?:الدفع )?(?:كاش|نقدا|نقد|عند الاستلام)"
PICKUP = (r"(?:we |i )?(?:will |'?ll )?(?:self[- ]?)?(?:collect|pick(?:ing)? ?up)(?: ourselves| myself| it| them)?"
          r"|ex[- ]?works|khud (?:utha|le|aa)\w*(?: lenge| lunga| jayenge)?|(?:utha|le) (?:lenge|lunga|jayenge)"
          r"|gaa?di bhej\w*(?: main khud)?|(?:ب?مر )?(?:و?ن?استلم\w*|استلام من \w+)(?: بنفسي)?|باجي(?: اخذ\w*)?|اخذه[ما]")
AFTER_SALES = r"\b(?:bill|invoice|dispatch\w*|received|refund|complaint)\b|فاتوره|وصلت|استلمنا"


def read(message: str, received: date) -> Inquiry:
    lang = detect_language(message)
    text = words_to_digits(normalise(message), lang)
    tax_id, text = take_tax_id(text)
    company, text = _company(message, text)
    text = hide_other_numbers(text)
    needed_by, text = take_date(text, received)
    payment, text = take_payment(text)
    zone, text = take_place(text)
    pickup, text = _take(rf"(?<!\w)({PICKUP})(?!\w)", text)
    items = _items(text)
    if not items or (all(i.qty is None for i in items) and re.search(AFTER_SALES, text)):
        return Inquiry(intent="other", language=lang)
    return Inquiry(intent="quote", language=lang, items=items, zone=zone, pickup=bool(pickup),
                   needed_by=needed_by, payment=payment, company=company, tax_id=tax_id)


# --- one job each: find something, take it out of the text, hand both back -------------------------------------------

def _take(pattern: str, text: str) -> tuple[str | None, str]:
    match = re.search(pattern, text)
    if not match:
        return None, text
    return match.group(1), text[:match.start()] + CUT + text[match.end():]


def take_tax_id(text: str) -> tuple[str | None, str]:
    tax = current().tax
    found, text = _take(rf"(?:{'|'.join(tax['id_labels'])})?[\s:#]*\b({tax['id_pattern']})\b", text)
    return (found.upper() if found else None), text


def _company(message: str, text: str) -> tuple[str | None, str]:
    ending = r"LLC|L\.L\.C\.?|(?:Pvt\.? |Private )?(?:Ltd\.?|Limited)|LLP|Contracting|Trading|Interiors|Enterprises|Group|Est\.?"
    match = (re.search(rf"((?:[A-Z][\w&.'-]*[ \t]+){{1,6}}(?:{ending}))", message)
             or re.search(r"((?:شركة|مؤسسة)[ \t]+[^\n،,.]+)", message))
    if not match:
        return None, text
    company = match.group(1).strip()
    return company, text.replace(normalise(company), CUT)


def hide_other_numbers(text: str) -> str:
    text = re.sub(r"(?:\+|00)?971[\d\s-]{7,}|\b05\d[\s-]?\d{3}[\s-]?\d{4}\b|(?:\+91[\s-]?)?\b[6-9]\d{9}\b", CUT, text)
    text = re.sub(r"(?:industrial area|street|road|plot|warehouse|villa|gate|phase|shop|office|sector|floor)\s*(?:no\.?\s*)?\d+",
                  CUT, text)
    return re.sub(r"(?m)^\s*(?:\d{1,2}[).]|[-•*])\s+", "", text)


def take_date(text: str, received: date) -> tuple[date | None, str]:
    lead = r"(?:(?:need(?:ed)? )?(?:by|before|on|until) |قبل |يوم )*"
    match = re.search(rf"{lead}\b(\d{{1,2}})[/-](\d{{1,2}})(?:[/-](\d{{2,4}}))?\b(?!\s*(?:inch|\"))", text)
    if match:
        day, month, year = int(match[1]), int(match[2]), match[3]
    else:
        match = re.search(rf"{lead}\b(\d{{1,2}})(?:st|nd|rd|th)? ({'|'.join(MONTHS)})[a-z]*\b", text)
        if match:
            day, month, year = int(match[1]), MONTHS[match[2]], None
    if match and 1 <= day <= 31 and 1 <= month <= 12:
        full = int(year) + (2000 if len(year) == 2 else 0) if year else received.year
        try:
            found = date(full, month, day)
            if not year and found < received:
                found = date(full + 1, month, day)
            return found, text[:match.start()] + CUT + text[match.end():]
        except ValueError:
            pass
    for pattern, days in ((TWO_DAYS, 2), (ONE_DAY, 1), (SAME_DAY, 0)):
        match = re.search(rf"{lead}(?<!\w)(?:{pattern})(?!\w)(?: morning| evening| tak)?", text)
        if match:
            return received + timedelta(days=days), text[:match.start()] + CUT + text[match.end():]
    for number, names in WEEKDAYS.items():
        match = re.search(rf"{lead}(?<!\w)(?:{'|'.join(names)})(?!\w)(?: ko| tak)?", text)
        if match:
            ahead = (number - received.weekday() - 1) % 7 + 1      # the next one, never today
            return received + timedelta(days=ahead), text[:match.start()] + CUT + text[match.end():]
    return None, text


def take_payment(text: str) -> tuple[str | None, str]:
    for pattern, days, kind in ((rf"(\d{{2,3}}) ?{DAYS} (?:ka )?({CREDIT}|{CHEQUE})(?!\w)", 1, 2),
                                (rf"(?<!\w)({CREDIT}|{CHEQUE}) (?:of |for )?(\d{{2,3}}) ?{DAYS}(?: ka)?", 2, 1)):
        match = re.search(pattern, text)
        if match:
            prefix = "pdc" if re.fullmatch(CHEQUE, match[kind]) else "credit"
            return f"{prefix}_{match[days]}", text[:match.start()] + CUT + text[match.end():]
    cash, text = _take(rf"(?<!\w)({CASH})(?!\w)", text)
    return ("cash" if cash else None), text


def take_place(text: str) -> tuple[str | None, str]:
    """The delivery zone. A zone named in the message always beats an area."""
    named, area = None, None
    for name, zone, is_zone in places():
        match = has_word(text, name)
        if match:
            named = named or (zone if is_zone else None)
            area = area or (None if is_zone else zone)
            text = text[:match.start()] + CUT + text[match.end():]
    return named or area, text


# --- items -----------------------------------------------------------------------------------------------------------

def _segments(text: str) -> list[str]:
    """Cut the message where one item ends and the next begins."""
    text = re.sub(r"(?<=\d) ?(?:x|by) ?(?=\d+ ?(?:x|by) ?\d)", "x", text)
    text = re.sub(r"(?<=[\d\w]) (?=و\w{3,})(?<=\d )", CUT, text)     # "200 ومفاتيح": و after a number means "and"
    parts = re.split(r"[\n;?؟!|+]|[,،]|\.(?!\d)| (?:and|n|&|plus|aur|و) ", text)
    return [re.sub(r"\s+", " ", re.sub(r" [-:] |:", " ", p)).strip() for p in parts if p.strip(" -:")]


def _sizes(segment: str, family: Family | None) -> tuple[list[float], str]:
    """Sizes in mm, and the segment without them, so that a size is never read as a quantity."""
    sizes: list[float] = []
    known = {s for p in family.products for s in p.sizes_mm} if family else set()

    def dims(match: re.Match) -> str:
        side = float(match[1]) * (10 if float(match[1]) <= 150 else 1)
        if side in known:
            sizes.append(side)
        return " "

    segment = re.sub(rf"({NUM}) ?(?:x|by) ?({NUM})(?: ?(?:mm|cm|m|سم|ملم|م)\b)?(?! ?(?:{UNIT_WORDS})\b)", dims, segment)
    scale = {"mm": 1, "ملم": 1, "مم": 1, "cm": 10, "سم": 10, "سانتي": 10, "سنتي": 10}

    def single(match: re.Match) -> str:
        sizes.append(float(match[1]) * scale.get(match[2], 25))      # trade sizes: 8 inch is sold as 200 mm
        return " "

    segment = re.sub(rf"({NUM}) ?(mm|cm|ملم|مم|سم|سانتي|سنتي|inch(?:es)?|انش|بوصه|\")(?!\w)", single, segment)
    if family and not sizes:                                         # "cable tray 300", "rebar 12"
        for alias in family.aliases:
            match = re.search(rf"{re.escape(alias)} ({NUM})(?! ?(?:{UNIT_WORDS})\b)(?!\w)", segment)
            size = next((s for s in (float(match[1]), float(match[1]) * 25) if s in known), None) if match else None
            if size:                                                 # in mm, or in inches: "monitor 24"
                sizes.append(size)
                segment = segment[:match.start(1)] + segment[match.end(1):]
                break
    return sizes, segment


def _quantity(segment: str, options: list[Product]) -> tuple[Decimal | None, str | None, str]:
    """The number the buyer wants and its unit. Counts beat measures, and a pack size ('18 ltr') is not a count."""
    marked = re.search(rf"(?:\bqty|\bquantity|عدد|الكميه|كميه) ?({NUM}) ?({UNIT_WORDS})?(?!\w)", segment)
    if marked:
        return Decimal(marked[1]), UNIT_OF.get(marked[2]), segment[:marked.start()] + segment[marked.end():]
    found = [(Decimal(m[1]), UNIT_OF[m[2]], m) for m in re.finditer(rf"({NUM}) ?({UNIT_WORDS})(?!\w)", segment)]
    packs = {(unit, size) for p in options for unit, size in p.contains.items()}
    counts = [f for f in found if f[1] not in ("kg", "ton", "sqm", "m", "litre")]
    measures = [f for f in found if f not in counts and (f[1], f[0]) not in packs]
    for qty, unit, match in counts[:1] or measures[:1]:
        return qty, unit, segment[:match.start()] + segment[match.end():]
    for _, _, match in found:
        segment = segment.replace(match[0], " ")
    bare = re.search(rf"(?<![\w.])({NUM})(?![\w.])", segment)
    if bare:
        return Decimal(bare[1]), None, segment[:bare.start()] + segment[bare.end():]
    return None, None, segment


def _items(text: str) -> list[ItemAsk]:
    items: list[ItemAsk] = []
    family: Family | None = None                                     # the last product family mentioned
    for segment in _segments(text):
        hit = find_family(segment)
        described = hit[0] if hit else family
        sizes, rest = _sizes(segment, described)
        about_same = bool(family) and (bool(sizes) or any(has_word(segment, w) for p in family.products for w in p.words))
        options = pick(described, segment, sizes) if hit or about_same else []
        for word in {w for p in options for w in p.words if re.search(r"\d", w)}:
            rest = re.sub(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", " ", rest)     # "512 gb" is a model, not a count
        qty, unit, rest = _quantity(rest, options)
        last = items[-1] if items else None
        if hit or about_same:
            family = described
            item = _item(segment, family, options, qty, unit)
            if last and last.qty is None and (last.sku == item.sku or item.sku in last.candidates):
                items[-1] = item                                     # "cement rate? 50 bags OPC cement"
            else:
                items.append(item)
        elif qty is not None:
            words = [w for w in re.findall(r"[^\W\d_]{2,}", rest) if w not in STOPWORDS and w not in UNIT_OF]
            if last and last.qty is None and not words:
                last.qty, last.unit = float(qty), unit               # "cement rate? 500 bags"
            elif words:
                items.append(ItemAsk(said=" ".join(words[:4]), qty=float(qty), unit=unit))
    return items


def _item(segment: str, family: Family, options: list[Product], qty: Decimal | None, unit: str | None) -> ItemAsk:
    said = re.sub(r"\s+", " ", segment)[:60]
    if not options:                                                  # right family, but not a size we sell
        size = re.search(rf"{NUM} ?(?:mm|cm|ملم|سم|inch|\")", segment)
        said = f"{size[0] if size else ''} {family.aliases[0]}".strip()
    return ItemAsk(said=said, sku=options[0].sku if len(options) == 1 else None,
                   candidates=[p.sku for p in options] if len(options) > 1 else [],
                   qty=float(qty) if qty is not None else None, unit=unit)
