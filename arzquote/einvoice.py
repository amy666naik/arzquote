"""Is this buyer's record ready for a UAE e-invoice? E-invoicing becomes mandatory in 2027, and each tax invoice then
needs nine buyer fields. Collecting them at quote time is cheaper than chasing them at invoice time.

Field numbers follow the Ministry of Finance list of mandatory fields, version 1.1 (28 October 2026). This is a
checklist, not a validator: a real invoice still goes through an Accredited Service Provider."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Inquiry

ASK = {
    "en": ("Before we issue your invoice, please send us:", {
        "name": "Company name as on the trade licence", "trn": "TRN (15 digits)",
        "address": "Registered address (building and street)", "city": "City", "emirate": "Emirate"}),
    "ar": ("قبل إصدار الفاتورة، يرجى تزويدنا بالتالي:", {
        "name": "اسم الشركة كما في الرخصة التجارية", "trn": "الرقم الضريبي (15 رقماً)",
        "address": "العنوان المسجل (المبنى والشارع)", "city": "المدينة", "emirate": "الإمارة"}),
    "hi": ("Invoice banane se pehle ye details bhej dijiye:", {
        "name": "Company ka naam (trade licence wala)", "trn": "TRN (15 digit)",
        "address": "Registered address (building aur street)", "city": "City", "emirate": "Emirate"}),
}


@dataclass(frozen=True)
class Field:
    number: int
    name: str
    value: str | None
    source: str            # "message", "worked out from the TRN" or "ask the buyer"
    ask: str | None = None


def buyer_fields(inquiry: Inquiry, address: str = "", city: str = "", emirate: str = "") -> list[Field]:
    """The nine buyer fields. The delivery site is not used as the address: it is often not the registered one."""
    trn = inquiry.tax_id

    def given(number: int, name: str, value: str | None, key: str) -> Field:
        return Field(number, name, value or None, "from the buyer" if value else "ask the buyer", None if value else key)

    def worked_out(number: int, name: str, value: str) -> Field:
        return Field(number, name, value if trn else None, "worked out from the TRN" if trn else "needs the TRN first")

    return [
        given(21, "Buyer name", inquiry.company, "name"),
        worked_out(22, "Buyer electronic address (first 10 digits of the TRN)", (trn or "")[:10]),
        worked_out(23, "Buyer electronic identifier", "0235"),
        given(24, "Buyer tax identifier (TRN)", trn, "trn"),
        worked_out(25, "Buyer tax scheme code", "VAT"),
        given(26, "Buyer address line 1", address, "address"),
        given(27, "Buyer city", city, "city"),
        given(28, "Buyer country subdivision (emirate)", emirate, "emirate"),
        worked_out(29, "Buyer country code", "AE"),
    ]


def request(fields: list[Field], lang: str) -> str:
    """One short message asking for everything still missing."""
    opening, names = ASK[lang]
    missing = [names[f.ask] for f in fields if f.ask]
    return "\n".join([opening, *(f"- {m}" for m in missing)]) if missing else ""
