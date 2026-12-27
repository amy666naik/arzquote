"""Every expected figure here was worked out by hand from data/catalog.json and data/pricing_rules.json."""

from decimal import Decimal as D

import pytest

from arzquote.catalog import get, products, to_selling_units
from arzquote.pricing import discount_rate, floor_price, price_lines, rules, totals


def quote(*items, emirate="Dubai", pickup=False):
    lines = price_lines([(get(sku), qty, None) for sku, qty in items])
    return lines, totals(lines, emirate, pickup)


def test_small_order_pays_list_price():
    # 100 x 14.50 = 1,450.00; delivery 150; VAT 5% of 1,600 = 80
    lines, t = quote(("CEM-OPC-50", 100))
    assert (lines[0].net_price, t.goods, t.delivery, t.vat, t.total) == (D("14.50"), D("1450.00"), D("150"), D("80.00"), D("1680.00"))


def test_volume_discount_and_rounding():
    # list 2,900 + 4,750 = 7,650, so 3% off: 14.065 rounds to 14.07; 95 becomes 92.15
    lines, t = quote(("CEM-OPC-50", 200), ("PLY-MAR-18", 50))
    assert [line.net_price for line in lines] == [D("14.07"), D("92.15")]
    assert (t.goods, t.saved, t.vat, t.total) == (D("7421.50"), D("228.50"), D("378.58"), D("7950.08"))


def test_discount_never_goes_below_the_margin_floor():
    # 12 mm rebar costs 24.10; 24.10 / 0.92 = 26.1957, so the floor is 26.20. 7% off 27.00 would be 25.11
    assert floor_price(get("RBR-12")) == D("26.20")
    lines, _ = quote(("RBR-12", 2000))
    assert lines[0].net_price == D("26.20")


@pytest.mark.parametrize("goods, rate", [("4999.99", "0"), ("5000", "0.03"), ("15000", "0.05"), ("39999", "0.05"), ("40000", "0.07")])
def test_discount_tiers(goods, rate):
    assert discount_rate(D(goods)) == D(rate)


def test_every_product_keeps_its_margin_at_the_biggest_discount():
    lowest = D(rules()["min_margin"])
    for product in products().values():
        net = price_lines([(product, 100_000, None)])[0].net_price
        assert (net - product.cost) / net >= lowest or net == product.price, product.sku


def test_delivery():
    assert quote(("PLY-MAR-18", 120))[1].delivery == 0                             # over 10,000 in Dubai
    assert quote(("PLY-MAR-18", 120), emirate="Fujairah")[1].delivery == D("350")  # but not in Fujairah
    assert quote(("CEM-OPC-50", 10), pickup=True)[1].delivery == 0
    assert quote(("CEM-OPC-50", 10), emirate=None)[1].delivery is None


@pytest.mark.parametrize("sku, qty, unit, expected", [
    ("RBR-12", "3", "ton", 282),        # 3,000 / 10.656 = 281.5
    ("GYP-STD-12", "120", "m", 42),     # "metres" of board means square metres: 120 / 2.88 = 41.7
    ("SIL-CLR-280", "3", "carton", 72), # exactly 72, not 73
    ("GLV-COT", "40", "pair", 4),       # 40 pairs is 3.33 dozen
    ("HLM-SAF", "2", "dozen", 24),
    ("PLY-MAR-18", "500", "kg", None),  # can't be worked out, so the buyer is asked
])
def test_unit_conversion(sku, qty, unit, expected):
    assert to_selling_units(get(sku), D(qty), unit) == expected
