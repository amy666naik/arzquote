"""Prices. Plain arithmetic on the rules in data/pricing_rules.json; no model output reaches this file except
a SKU and a quantity, and both have been checked by then."""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal
from functools import lru_cache

from .catalog import DATA, Product
from .models import QuoteLine, Totals

FILS = Decimal("0.01")


@lru_cache
def rules() -> dict:
    return json.loads((DATA / "pricing_rules.json").read_text(encoding="utf-8"))


def money(value: Decimal) -> Decimal:
    return value.quantize(FILS, rounding=ROUND_HALF_UP)


def discount_rate(list_total: Decimal) -> Decimal:
    for tier in rules()["discount_tiers"]:
        if list_total >= Decimal(tier["goods_from"]):
            return Decimal(tier["rate"])
    return Decimal(0)


def floor_price(product: Product) -> Decimal:
    """The lowest unit price that still keeps the minimum margin."""
    return (product.cost / (1 - Decimal(rules()["min_margin"]))).quantize(FILS, rounding=ROUND_UP)


def price_lines(asked: list[tuple[Product, int, str | None]], lang: str = "en") -> list[QuoteLine]:
    """Apply the volume discount to every line, but never go below a product's floor price."""
    rate = discount_rate(sum((p.price * q for p, q, _ in asked), Decimal(0)))
    lines = []
    for product, qty, converted in asked:
        net = max(money(product.price * (1 - rate)), min(floor_price(product), product.price))
        lines.append(QuoteLine(sku=product.sku, name=product.name[lang], qty=qty, unit=product.unit,
                               uom_code=product.uom_code, list_price=product.price, net_price=net,
                               amount=money(net * qty), converted_from=converted))
    return lines


def delivery_fee(goods: Decimal, emirate: str | None, pickup: bool) -> Decimal | None:
    """None means we can't say yet, because the buyer hasn't said where."""
    if pickup:
        return Decimal(0)
    if emirate is None:
        return None
    r = rules()
    if goods >= Decimal(r["free_delivery_from"]) and emirate in r["free_delivery_emirates"]:
        return Decimal(0)
    return Decimal(r["delivery_fee"][emirate])


def totals(lines: list[QuoteLine], emirate: str | None, pickup: bool) -> Totals:
    goods = sum((line.amount for line in lines), Decimal(0))
    listed = sum((line.list_price * line.qty for line in lines), Decimal(0))
    delivery = delivery_fee(goods, emirate, pickup)
    subtotal = goods + (delivery or Decimal(0))
    vat = money(subtotal * Decimal(rules()["vat_rate"]))
    return Totals(goods=money(goods), saved=money(listed - goods), delivery=delivery, subtotal=money(subtotal),
                  vat=vat, total=money(subtotal + vat))
