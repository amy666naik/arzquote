"""Prices. Plain arithmetic on the rules in the customer's business.json; no model output reaches this file except
a SKU and a quantity, and both have been checked by then."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, ROUND_UP, Decimal

from .business import current
from .catalog import Product
from .models import QuoteLine, Totals

CENT = Decimal("0.01")


def rules() -> dict:
    return current().pricing


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def discount_rate(list_total: Decimal) -> Decimal:
    for tier in rules()["discount_tiers"]:
        if list_total >= Decimal(tier["goods_from"]):
            return Decimal(tier["rate"])
    return Decimal(0)


def floor_price(product: Product) -> Decimal:
    """The lowest unit price that still keeps the minimum margin."""
    return (product.cost / (1 - Decimal(rules()["min_margin"]))).quantize(CENT, rounding=ROUND_UP)


def price_lines(asked: list[tuple[Product, int, str | None]], lang: str = "en") -> list[QuoteLine]:
    """Apply the volume discount to every line, but never go below a product's floor price."""
    rate = discount_rate(sum((p.price * q for p, q, _ in asked), Decimal(0)))
    lines = []
    for product, qty, converted in asked:
        net = max(money(product.price * (1 - rate)), min(floor_price(product), product.price))
        lines.append(QuoteLine(sku=product.sku, name=product.title(lang), qty=qty, unit=product.unit,
                               uom_code=product.uom_code, list_price=product.price, net_price=net,
                               amount=money(net * qty), converted_from=converted))
    return lines


def delivery_fee(goods: Decimal, zone: str | None, pickup: bool) -> Decimal | None:
    """None means we can't say yet, because the buyer hasn't said where."""
    if pickup:
        return Decimal(0)
    if zone is None:
        return None
    r = rules()
    if goods >= Decimal(r["free_delivery_from"]) and zone in r["free_delivery_zones"]:
        return Decimal(0)
    return Decimal(r["delivery_fee"][zone])


def totals(lines: list[QuoteLine], zone: str | None, pickup: bool) -> Totals:
    goods = sum((line.amount for line in lines), Decimal(0))
    listed = sum((line.list_price * line.qty for line in lines), Decimal(0))
    delivery = delivery_fee(goods, zone, pickup)
    subtotal = goods + (delivery or Decimal(0))
    tax = money(subtotal * Decimal(current().tax["rate"]))
    return Totals(goods=money(goods), saved=money(listed - goods), delivery=delivery, subtotal=money(subtotal),
                  tax=tax, total=money(subtotal + tax))
