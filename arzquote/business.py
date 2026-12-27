"""The company we are quoting for. Everything that differs from one company to the next lives in data/<business>/, so a
new company means new data files, not new code."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULT = "dubai-building"
_current: ContextVar[str | None] = ContextVar("business", default=None)


@dataclass(frozen=True)
class Business:
    key: str
    name: dict[str, str]
    label: str                         # for menus: "Building materials, Dubai"
    about: str                         # for the model: "a building-materials trader in Dubai"
    currency: dict
    utc_offset_hours: float
    tax: dict
    zone_word: str                     # what this company calls a delivery area: emirate, city
    zones: dict[str, dict[str, str]]
    place_example: str
    pricing: dict
    case: dict                         # starting numbers for the business case page
    samples: dict[str, str]
    reader_notes: tuple[str, ...] = ()
    second_language: str | None = None
    zone_word_ar: str = "المدينة"
    einvoice: str | None = None

    @property
    def zone_time(self) -> timezone:
        return timezone(timedelta(hours=self.utc_offset_hours))

    def today(self) -> date:
        """The date where the business is. A server on UTC would get "tomorrow" wrong for part of the day."""
        return datetime.now(self.zone_time).date()

    def called(self, lang: str) -> str:
        return self.name.get(lang, self.name["en"])

    def zone_name(self, zone: str, lang: str) -> str:
        return self.zones[zone].get(lang, zone)

    def zones_word(self, lang: str) -> str:
        """'emirate' or 'city', as the reply should say it."""
        return {"ar": self.zone_word_ar}.get(lang) or self.zone_word

    def tax_line(self, lang: str = "en") -> str:
        """'VAT 5%', in the reply's language where there is a word for it."""
        name = self.tax.get(f"name_{lang}", self.tax["name"])
        return f"{name} {(Decimal(self.tax['rate']) * 100).normalize():f}%"

    def cash(self, value: Decimal, lang: str = "en", decimals: int = 2) -> str:
        """Money the way this company writes it: AED 1,250.00, 1,250.00 درهم or ₹1,25,000.00."""
        number = self.grouped(value, decimals)
        suffix = self.currency.get(f"suffix_{lang}")
        return f"{number}{suffix}" if suffix else f"{self.currency['prefix']}{number}"

    def grouped(self, value: Decimal, decimals: int = 2) -> str:
        if self.currency["grouping"] != "indian":
            return f"{value:,.{decimals}f}"
        whole, dot, cents = f"{abs(value):.{decimals}f}".partition(".")
        head = re.sub(r"(?<=\d)(?=(?:\d{2})+$)", ",", whole[:-3])      # 1,25,000 and not 125,000
        return f"{'-' if value < 0 else ''}{head}{',' if head else ''}{whole[-3:]}{dot}{cents}"


@lru_cache
def load(key: str) -> Business:
    folder = DATA / key
    if not re.fullmatch(r"[a-z0-9-]+", key) or not (folder / "business.json").exists():
        raise KeyError(f"There is no business called {key!r}. Choose from: {', '.join(every())}")
    raw = json.loads((folder / "business.json").read_text(encoding="utf-8"))
    raw.pop("note", None)
    return Business(key=key, **{**raw, "reader_notes": tuple(raw.get("reader_notes", ()))})


def every() -> list[str]:
    """All the businesses that have a folder, the default one first."""
    return sorted((p.parent.name for p in DATA.glob("*/business.json")), key=lambda k: (k != DEFAULT, k))


def current() -> Business:
    return load(_current.get() or os.getenv("BUSINESS", "").strip() or DEFAULT)


@contextmanager
def use(key: str | None) -> Iterator[Business]:
    """Work for one business until the block ends. None keeps the current one."""
    token = _current.set(load(key).key if key else _current.get())
    try:
        yield current()
    finally:
        _current.reset(token)
