"""The reply, written from templates in the buyer's language. No model writes it, so no number in it can drift
from the quote."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .models import Draft

SELLER = {"en": "Marsa Dune Building Materials", "ar": "مرسى ديون لمواد البناء", "hi": "Marsa Dune Building Materials"}

EMIRATES_AR = {"Dubai": "دبي", "Abu Dhabi": "أبوظبي", "Sharjah": "الشارقة", "Ajman": "عجمان",
               "Umm Al Quwain": "أم القيوين", "Ras Al Khaimah": "رأس الخيمة", "Fujairah": "الفجيرة"}

UNIT_NAMES = {
    "en": {"bag": "bags", "pc": "pieces", "count": "pieces", "drum": "drums", "roll": "rolls", "coil": "coils",
           "dozen": "dozen", "ton": "tons", "kg": "kg", "sqm": "sqm", "m": "m", "litre": "litres",
           "carton": "cartons", "pair": "pairs"},
    "ar": {"bag": "كيس", "pc": "قطعة", "count": "قطعة", "drum": "درام", "roll": "رول", "coil": "لفة",
           "dozen": "درزن", "ton": "طن", "kg": "كجم", "sqm": "متر مربع", "m": "متر", "litre": "لتر",
           "carton": "كرتون", "pair": "زوج"},
    "hi": {"bag": "bag", "pc": "piece", "count": "piece", "drum": "drum", "roll": "roll", "coil": "coil",
           "dozen": "dozen", "ton": "ton", "kg": "kg", "sqm": "sqm", "m": "meter", "litre": "litre",
           "carton": "carton", "pair": "jodi"},
}

T = {
    "en": {
        "quote": "Hello, thank you for your message. Here is our quote:",
        "ask": "Hello, thank you for your message. Before we can quote, please tell us:",
        "sorry": "Hello, thank you for your message.",
        "line": "- {name}: {qty} x AED {net} = AED {amount}",
        "same": "  ({was} = {qty} {unit})",
        "saved": "Discount already included: AED {saved}",
        "delivery": "Delivery to {place}: AED {fee}", "free": "Delivery to {place}: free",
        "collect": "Collection from our yard: no charge", "unknown": "Delivery: added once we know the location",
        "vat": "VAT 5%: AED {vat}", "total": "Total: AED {total}", "before": "Total before delivery: AED {total}",
        "ready": "Ready on {ready}.",
        "late": "We cannot make {needed}. The earliest date is {ready}.",
        "credit": "Payment: {days} days credit.", "pdc": "Payment: post-dated cheque, {days} days.",
        "none": "Sorry, we do not stock: {names}.",
        "confirm": "Please confirm:",
        "option": "   - {name}: AED {price}",
        "valid": "Prices are valid until {valid}.",
        "q_qty": "How many {unit} of {name} do you need?",
        "q_qty_any": "What quantity do you need?",
        "q_which": "Which one do you need?",
        "q_unit": "Please give the quantity of {name} in {unit}.",
        "q_place": "Where should we deliver (emirate and area), or will you collect?",
    },
    "ar": {
        "quote": "السلام عليكم، شكراً لتواصلكم معنا. هذا عرض السعر:",
        "ask": "السلام عليكم، شكراً لتواصلكم معنا. قبل إرسال السعر، يرجى إفادتنا بالتالي:",
        "sorry": "السلام عليكم، شكراً لتواصلكم معنا.",
        "line": "- {name}: {qty} × {net} درهم = {amount} درهم",
        "same": "  ({was} = {qty} {unit})",
        "saved": "الخصم المشمول في السعر: {saved} درهم",
        "delivery": "التوصيل إلى {place}: {fee} درهم", "free": "التوصيل إلى {place}: مجاني",
        "collect": "الاستلام من مستودعنا: بدون رسوم", "unknown": "رسوم التوصيل: تضاف بعد معرفة الموقع",
        "vat": "ضريبة القيمة المضافة 5%: {vat} درهم", "total": "الإجمالي: {total} درهم",
        "before": "الإجمالي قبل التوصيل: {total} درهم",
        "ready": "سيكون الطلب جاهزاً بتاريخ {ready}.",
        "late": "نعتذر، لا يمكننا التسليم بتاريخ {needed}. أقرب موعد هو {ready}.",
        "credit": "الدفع: آجل لمدة {days} يوماً.", "pdc": "الدفع: شيك مؤجل لمدة {days} يوماً.",
        "none": "نعتذر، هذه الأصناف غير متوفرة لدينا: {names}.",
        "confirm": "يرجى التأكيد:",
        "option": "   - {name}: {price} درهم",
        "valid": "الأسعار سارية حتى {valid}.",
        "q_qty": "ما الكمية المطلوبة من {name}؟",
        "q_qty_any": "ما الكمية المطلوبة؟",
        "q_which": "أي نوع تحتاج؟",
        "q_unit": "يرجى تحديد كمية {name} بوحدة: {unit}.",
        "q_place": "أين موقع التوصيل (الإمارة والمنطقة)، أم ستستلمون الطلب بأنفسكم؟",
    },
    "hi": {
        "quote": "Salam, message ke liye shukriya. Ye raha aapka quote:",
        "ask": "Salam, message ke liye shukriya. Rate dene se pehle ye bata dijiye:",
        "sorry": "Salam, message ke liye shukriya.",
        "line": "- {name}: {qty} x AED {net} = AED {amount}",
        "same": "  ({was} = {qty} {unit})",
        "saved": "Discount rate me shamil hai: AED {saved}",
        "delivery": "{place} delivery: AED {fee}", "free": "{place} delivery: free",
        "collect": "Hamare yard se pickup: koi charge nahi", "unknown": "Delivery charge: location milne ke baad add hoga",
        "vat": "VAT 5%: AED {vat}", "total": "Total: AED {total}", "before": "Total (delivery ke bina): AED {total}",
        "ready": "Maal {ready} ko ready hoga.",
        "late": "{needed} tak possible nahi hai. Sabse jaldi {ready} ko milega.",
        "credit": "Payment: {days} din credit.", "pdc": "Payment: PDC, {days} din.",
        "none": "Sorry, ye hamare paas nahi hai: {names}.",
        "confirm": "Ye confirm kar dijiye:",
        "option": "   - {name}: AED {price}",
        "valid": "Rate {valid} tak valid hai.",
        "q_qty": "{name} kitne {unit} chahiye?",
        "q_qty_any": "Kitni quantity chahiye?",
        "q_which": "Kaunsa wala chahiye?",
        "q_unit": "{name} ki quantity {unit} me bata dijiye.",
        "q_place": "Delivery kahan karni hai (emirate aur area), ya aap khud pickup karenge?",
    },
}


def amount(value: Decimal) -> str:
    return f"{value:,.2f}"


def day(value: date, lang: str) -> str:
    return f"{value:%d/%m/%Y}" if lang == "ar" else f"{value.day} {value:%b %Y}"


def place(emirate: str, lang: str) -> str:
    return EMIRATES_AR[emirate] if lang == "ar" else emirate


def write(draft: Draft) -> str:
    """The message staff will read, edit if they want to, and approve."""
    lang = draft.inquiry.language
    t = T[lang]
    if draft.status == "not_a_quote":
        return ""
    out = [t["quote"] if draft.lines else t["ask"] if draft.questions else t["sorry"], ""]
    for line in draft.lines:
        out.append(t["line"].format(name=line.name, qty=f"{line.qty:,}", net=amount(line.net_price), amount=amount(line.amount)))
        if line.converted_from:
            out.append(t["same"].format(was=line.converted_from, qty=f"{line.qty:,}", unit=UNIT_NAMES[lang][line.unit]))
    if draft.totals and draft.lines:
        s, inq = draft.totals, draft.inquiry
        out.append("")
        if s.saved > 0:
            out.append(t["saved"].format(saved=amount(s.saved)))
        if inq.pickup:
            out.append(t["collect"])
        elif s.delivery is None:
            out.append(t["unknown"])
        else:
            out.append(t["delivery" if s.delivery else "free"].format(place=place(inq.emirate, lang), fee=amount(s.delivery)))
        out.append(t["vat"].format(vat=amount(s.vat)))
        out.append(t["before" if s.delivery is None else "total"].format(total=amount(s.total)))
        out.append("")
        late = inq.needed_by and draft.ready_on and inq.needed_by < draft.ready_on
        out.append(t["late" if late else "ready"].format(ready=day(draft.ready_on, lang),
                                                         needed=day(inq.needed_by, lang) if late else ""))
        if inq.payment and inq.payment != "cash":
            kind, days = inq.payment.split("_")             # staff can't approve this line without a manager
            out.append(t[kind].format(days=days))
    if draft.not_stocked:
        out.append(t["none"].format(names=("، " if lang == "ar" else ", ").join(draft.not_stocked)))
    if draft.questions:
        if draft.lines or draft.not_stocked:
            out += ["", t["confirm"]]
        for number, question in enumerate(draft.questions, 1):
            out.append(f"{number}. {question.text}")
            out += [t["option"].format(name=o.name, price=amount(o.price)) for o in question.options]
    if draft.lines and draft.valid_until:
        out += ["", t["valid"].format(valid=day(draft.valid_until, lang))]
    out += ["", SELLER[lang]]
    return "\n".join(out)
