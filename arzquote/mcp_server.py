"""The same catalogue and prices as MCP tools, so staff can use them from an AI assistant they already have.

    python -m arzquote.mcp_server            see the README for how to add it to an assistant

It works for one business at a time: the default one, or the one named in the BUSINESS setting.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from . import catalog, pricing
from .business import current
from .env import load_env
from .extract_llm import Settings
from .models import Unit
from .pipeline import make_draft

server = MCPServer("ArzQuote", instructions="Quotes from one company's own price list. Always take prices and totals "
                                            "from these tools and never work them out yourself. Drafts need a person's "
                                            "approval before they go to a buyer.")

# Every tool only reads: nothing is saved or sent, and calling one twice changes nothing.
LOCAL = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
# draft_quote is the only one that can go outside: it sends the message to a language model, if one is set up.
MAY_ASK_MODEL = LOCAL.model_copy(update={"open_world_hint": True})


class Item(BaseModel):
    sku: str = Field(description="A SKU from search_products")
    quantity: float = Field(gt=0, le=100_000)
    unit: Unit | None = Field(None, description="The buyer's unit, such as ton or sqm. Leave out for selling units")


@server.tool(annotations=LOCAL)
def search_products(query: str) -> list[dict]:
    """Find products by name in English, Arabic or Hinglish. Returns the list price before tax, and the stock."""
    return [{"sku": p.sku, "name": p.title(), "price": current().cash(p.price), "per": p.unit, "in_stock": p.stock,
             "lead_days": p.lead_days} for p in catalog.search(query)]


@server.tool(annotations=LOCAL)
def price_items(items: list[Item], deliver_to: str | None = None, pickup: bool = False) -> dict:
    """Price a list of items, with volume discount, delivery and tax. deliver_to is a delivery zone, such as Dubai."""
    zones = current().zones
    if deliver_to is not None and deliver_to not in zones:
        return {"problems": [f"We don't deliver to {deliver_to}. Choose from {', '.join(zones)}, or use pickup"]}
    priced, problems = [], []
    for item in items:
        product = catalog.get(item.sku)
        if product is None:
            problems.append(f"{item.sku} is not in the catalogue")
            continue
        qty = catalog.to_selling_units(product, Decimal(str(item.quantity)), item.unit)
        if qty is None:
            problems.append(f"{item.sku} is sold per {product.unit}; {item.unit} can't be converted")
            continue
        priced.append((product, qty, None))
    if not priced:
        return {"problems": problems}
    lines = pricing.price_lines(priced)
    return {"currency": current().currency["code"], "lines": [line.model_dump(mode="json", exclude={"converted_from"}) for line in lines],
            "totals": pricing.totals(lines, deliver_to, pickup).model_dump(mode="json"), "problems": problems}


@server.tool(annotations=MAY_ASK_MODEL)
def draft_quote(message: str) -> dict:
    """Turn a buyer's message, copied as it is, into a quote draft with warnings and a reply in the buyer's language."""
    draft = make_draft(message, settings=Settings.from_env())
    status: Literal["ready", "needs_buyer", "needs_manager", "check", "not_a_quote"] = draft.status
    return {"status": status, "warnings": [f.text for f in draft.flags], "reply": draft.reply,
            "total": current().cash(draft.totals.total) if draft.totals else None}


if __name__ == "__main__":
    load_env()
    server.run()
