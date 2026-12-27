"""The product list, the place names and the lookups on them."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache

from rapidfuzz import fuzz

from .business import DATA, current
from .text import has_word, normalise


@dataclass(frozen=True)
class Product:
    sku: str
    family: str
    name: dict[str, str]
    words: tuple[str, ...]
    sizes_mm: tuple[float, ...]
    unit: str
    uom_code: str
    price: Decimal
    cost: Decimal
    stock: int
    lead_days: int
    contains: dict[str, Decimal]
    packs: dict[str, int]

    def title(self, lang: str = "en") -> str:
        return self.name.get(lang, self.name["en"])


@dataclass(frozen=True)
class Family:
    key: str
    name: dict[str, str]
    aliases: tuple[str, ...]
    products: tuple[Product, ...]
    default_sku: str | None = None
    question: dict[str, str] = field(default_factory=dict)


def families() -> dict[str, Family]:
    return _families(current().key)


@lru_cache
def _families(business: str) -> dict[str, Family]:
    raw = json.loads((DATA / business / "catalog.json").read_text(encoding="utf-8"))
    out = {}
    for f in raw["families"]:
        products = tuple(
            Product(p["sku"], f["key"], p["name"], tuple(normalise(w) for w in p["words"]),
                    tuple(float(s) for s in p["sizes_mm"]), p["unit"], p["uom_code"], Decimal(p["price"]),
                    Decimal(p["cost"]), p["stock"], p["lead_days"],
                    {k: Decimal(v) for k, v in p["contains"].items()}, dict(p["packs"]))
            for p in f["products"])
        aliases = tuple(sorted({normalise(a) for a in f["aliases"]}, key=lambda a: (-len(a), a)))
        out[f["key"]] = Family(f["key"], f["name"], aliases, products, f.get("default_sku"), f.get("question", {}))
    return out


def products() -> dict[str, Product]:
    return {p.sku: p for f in families().values() for p in f.products}


def get(sku: str | None) -> Product | None:
    return products().get(sku or "")


def find_family(text: str) -> tuple[Family, re.Match | None] | None:
    """The product family named in some normalised text. The longest name wins; small typos are allowed."""
    best: tuple[int, Family, re.Match] | None = None
    for family in families().values():
        for alias in family.aliases:
            match = has_word(text, alias)
            if match and (best is None or len(alias) > best[0]):
                best = (len(alias), family, match)
                break
    if best:
        return best[1], best[2]
    for word in re.findall(r"[a-z]{5,}", text):
        for family in families().values():
            for alias in family.aliases:
                if " " not in alias and len(alias) >= 5 and fuzz.ratio(word, alias) >= 85:
                    return family, re.search(re.escape(word), text)
    return None


def pick(family: Family, text: str, sizes: list[float]) -> list[Product]:
    """The products in a family that fit the buyer's words and sizes. One means a match, none means not stocked."""
    scored = []
    for p in family.products:
        if sizes and p.sizes_mm:
            if not any(math.isclose(s, have, abs_tol=0.5) for s in sizes for have in p.sizes_mm):
                continue
            score = 3
        else:
            score = 0
        score += 2 * sum(bool(has_word(text, w)) for w in p.words)
        scored.append((score, p))
    if not scored:
        return []
    top = max(s for s, _ in scored)
    best = [p for s, p in scored if s == top]
    if len(best) > 1 and family.default_sku:
        best = [p for p in best if p.sku == family.default_sku] or best
    return best


def to_selling_units(product: Product, qty: Decimal, unit: str | None) -> int | None:
    """Turn the buyer's quantity into whole selling units: 3 tons of 12 mm bar is 282 bars. None if it can't be done."""
    if unit in product.packs:
        return math.ceil(qty * product.packs[unit])
    if unit == "m" and "m" not in product.contains and "sqm" in product.contains:
        unit = "sqm"                                   # "100 metres of board" means square metres
    if unit in product.contains:
        return math.ceil(qty / product.contains[unit])
    if unit in ("kg", "ton", "sqm", "m", "litre", "carton"):
        return None
    if unit == "dozen" and product.unit != "dozen":
        qty *= 12
    if unit == "pair" and product.unit != "pair":
        return None
    return math.ceil(qty)


def places() -> list[tuple[str, str, bool]]:
    """(name, delivery zone, is the zone itself), longest first."""
    return _places(current().key)


@lru_cache
def _places(business: str) -> list[tuple[str, str, bool]]:
    raw = json.loads((DATA / business / "places.json").read_text(encoding="utf-8"))
    rows = [(normalise(n), z, True) for z, names in raw["zones"].items() for n in names]
    rows += [(normalise(n), z, False) for z, names in raw["areas"].items() for n in names]
    return sorted(rows, key=lambda r: len(r[0]), reverse=True)


def search(query: str, limit: int = 5) -> list[Product]:
    """Free-text product search for staff and for the MCP tool."""
    text = normalise(query)
    hit = find_family(text)
    if hit:
        found = pick(hit[0], text, []) or list(hit[0].products)
        rest = [p for p in hit[0].products if p not in found]
        return (found + rest)[:limit]
    ranked = sorted(products().values(),
                    key=lambda p: max(fuzz.partial_ratio(text, normalise(n)) for n in p.name.values()), reverse=True)
    return [p for p in ranked if max(fuzz.partial_ratio(text, normalise(n)) for n in p.name.values()) >= 70][:limit]
