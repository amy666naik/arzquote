"""The shapes that move through the pipeline: what was asked, then what we offer."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Lang = Literal["en", "ar", "hi"]
Emirate = Literal["Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Umm Al Quwain", "Ras Al Khaimah", "Fujairah"]
Unit = Literal["bag", "count", "kg", "ton", "sqm", "m", "litre", "drum", "roll", "coil", "dozen", "pair", "carton"]


class ItemAsk(BaseModel):
    """One product the buyer asked about, before any pricing."""

    model_config = ConfigDict(extra="ignore")

    said: str = Field(description="The buyer's own words for the product")
    sku: str | None = Field(None, description="Catalogue SKU, only when exactly one product fits")
    candidates: list[str] = Field(default_factory=list, description="SKUs, when two or more products could fit")
    qty: float | None = Field(None, description="The number the buyer wrote, not converted. Null if not given")
    unit: Unit | None = Field(None, description="The unit the buyer used for that number")


class Inquiry(BaseModel):
    """What a message asks for. An extractor (rules or LLM) fills this in; it never holds a price."""

    model_config = ConfigDict(extra="ignore")

    intent: Literal["quote", "other"] = Field(description="'quote' if the buyer wants a price or to buy")
    language: Lang
    items: list[ItemAsk] = Field(default_factory=list)
    emirate: Emirate | None = None
    pickup: bool = Field(False, description="True if the buyer will collect the goods")
    needed_by: date | None = None
    payment: str | None = Field(None, description="cash, credit_<days> or pdc_<days>. Null if not mentioned")
    company: str | None = None
    trn: str | None = Field(None, description="15-digit UAE tax registration number")

    @field_validator("payment")
    @classmethod
    def _payment_format(cls, value: str | None) -> str | None:
        if value in (None, "", "null"):
            return None
        kind, _, days = value.partition("_")
        if value == "cash" or (kind in ("credit", "pdc") and days.isdigit()):
            return value
        raise ValueError("payment must be cash, credit_<days> or pdc_<days>")


class QuoteLine(BaseModel):
    sku: str
    name: str
    qty: int
    unit: str
    uom_code: str
    list_price: Decimal
    net_price: Decimal
    amount: Decimal
    converted_from: str | None = None


class Totals(BaseModel):
    goods: Decimal
    saved: Decimal
    delivery: Decimal | None
    subtotal: Decimal
    vat: Decimal
    total: Decimal


class Option(BaseModel):
    """A product offered as a choice because the buyer's words fit more than one."""

    sku: str
    name: str
    unit: str
    price: Decimal


class Question(BaseModel):
    code: str
    text: str
    options: list[Option] = Field(default_factory=list)


class Flag(BaseModel):
    """A note for staff. 'check' has to be ticked off before approval, 'manager' needs sign-off, 'note' is information."""

    code: str
    level: Literal["check", "manager", "note"]
    text: str


class Draft(BaseModel):
    """Everything staff see before they approve."""

    received: date
    message: str
    read_by: str
    inquiry: Inquiry
    status: Literal["ready", "needs_buyer", "needs_manager", "check", "not_a_quote"]
    lines: list[QuoteLine] = Field(default_factory=list)
    totals: Totals | None = None
    not_stocked: list[str] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)
    flags: list[Flag] = Field(default_factory=list)
    ready_on: date | None = None
    valid_until: date | None = None
    reply: str = ""
    ms: int = 0
    cached: bool = False
    tokens_in: int = 0
    tokens_out: int = 0
