import asyncio
import json

import mcp
import pytest

from arzquote.business import load
from arzquote.mcp_server import server
from arzquote.roi import Inputs, case


def call(name, **arguments):
    async def go():
        async with mcp.Client(server) as client:
            return await client.call_tool(name, arguments)
    return asyncio.run(go())


def test_tools_are_listed():
    async def go():
        async with mcp.Client(server) as client:
            return {t.name for t in (await client.list_tools()).tools}
    assert asyncio.run(go()) == {"search_products", "price_items", "draft_quote"}


def test_tools_say_they_only_read():
    async def go():
        async with mcp.Client(server) as client:
            return {t.name: t.annotations for t in (await client.list_tools()).tools}
    hints = asyncio.run(go())
    assert all(h.read_only_hint and h.idempotent_hint and h.destructive_hint is False for h in hints.values())
    assert {name for name, h in hints.items() if h.open_world_hint} == {"draft_quote"}


def test_search_works_in_arabic_and_hides_cost():
    text = call("search_products", query="اسمنت").content[0].text
    assert "CEM-OPC-50" in text and "cost" not in text


def test_price_items_matches_the_desk():
    result = call("price_items", items=[{"sku": "RBR-12", "quantity": 3, "unit": "ton"}], deliver_to="Sharjah")
    # 282 bars at the 26.20 floor is 7,388.40; delivery 180; VAT 378.42
    data = json.loads(result.content[0].text)
    assert data["totals"]["total"] == "7946.82" and data["lines"][0]["qty"] == 282


def test_unknown_products_are_refused_not_priced():
    assert "not in the catalogue" in call("price_items", items=[{"sku": "NOPE", "quantity": 1}]).content[0].text


def test_business_case_by_hand():
    # 40 x 26 x 8 min = 138.67 h; x 36 = 4,992; less 1,200 = 3,792; 20,000 / 3,792 = 5.27 months
    start = load("dubai-building").case
    r = case(Inputs(**start))
    assert r.hours_saved == pytest.approx(138.67, abs=0.01) and r.saving == pytest.approx(4992)
    assert r.net_monthly == pytest.approx(3792) and r.payback_months == pytest.approx(5.27, abs=0.01)
    assert r.first_year == pytest.approx(25_504) and r.orders_to_cover == pytest.approx(1.47, abs=0.01)
    assert case(Inputs(**{**start, "minutes_with": 12})).payback_months is None
