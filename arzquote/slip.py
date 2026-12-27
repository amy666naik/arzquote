"""The quote drawn as a quotation slip, the paper form it replaces. In the UAE that form is in English and Arabic."""

from __future__ import annotations

import re
from html import escape

from .business import current
from .catalog import get
from .models import Draft

CSS = """<style>
.slip{--ink:#0B6B47;--red:#C4262E;--line:#A9C4B7;background:#fff;color:#16201C;border:1.5px solid var(--ink);
  padding:1.1rem 1.25rem 1rem;font-variant-numeric:tabular-nums;line-height:1.45}
.slip .head,.slip .meta{display:flex;justify-content:space-between;gap:1rem;color:var(--ink)}
.slip .head{border-bottom:1.5px solid var(--ink);padding-bottom:.6rem;font-weight:600;font-size:1.05rem}
.slip .head div+div{text-align:right}
.slip .meta{padding:.6rem 0 .75rem;align-items:baseline;flex-wrap:wrap}
.slip .title{font-weight:600}
.slip .no{color:var(--red);font-weight:600;font-size:1.1rem}
.slip table{width:100%;border-collapse:collapse;margin:0}
.slip th{color:var(--ink);font-weight:600;font-size:.82rem;line-height:1.3;text-align:right;vertical-align:bottom;white-space:nowrap;
  border:0;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);padding:.4rem .35rem}
.slip th span{display:block;font-weight:400}
.slip th:first-child,.slip td:first-child{text-align:left;padding-left:0}
.slip th:last-child,.slip td:last-child{padding-right:0}
.slip td{border:0;border-bottom:1px solid var(--line);padding:.5rem .35rem;text-align:right;vertical-align:top}
.slip td+td{white-space:nowrap}
.slip td small{display:block;color:#5A6962;font-size:.8rem}
.slip .sum td{border:0;padding:.22rem 0 0}
.slip .sum td:first-child{text-align:right;padding-right:1rem;color:#43524B}
.slip .sum tr.total td{font-weight:600;font-size:1.12rem;color:var(--ink);padding-top:.45rem}
.slip .foot{border-top:1px solid var(--line);margin-top:.8rem;padding-top:.6rem;font-size:.85rem;color:#43524B}
.slip .open{color:#43524B;padding:.6rem 0}
@media (max-width:640px){.slip{padding:.9rem .8rem}.slip td,.slip th{padding-left:.2rem;padding-right:.2rem}
  .slip .head{font-size:.95rem}}
</style>"""


AR = {"Description": "البيان", "Quantity": "الكمية", "Unit price": "سعر الوحدة", "Amount": "المبلغ", "Quotation": "عرض سعر",
      "Total": "الإجمالي"}


def _as_written(said: str, message: str) -> str:
    """The rules reader turns the Hindi "do" (give) into "give", so that it isn't read as two. Show the buyer's own word."""
    return said if re.search(r"\bgive\b", message, re.I) else re.sub(r"\bgive\b", "do", said)


def render(draft: Draft, number: int) -> str:
    """Safe to show as HTML: everything the buyer wrote is escaped."""
    q, t, b = draft.inquiry, draft.totals, current()
    arabic = b.second_language == "ar"

    def two(text: str, ar: str | None = None) -> str:
        ar = ar or AR.get(text)
        return f'{escape(text)} <span lang="ar" dir="rtl">{escape(ar)}</span>' if arabic and ar else escape(text)

    said = {i.sku: _as_written(i.said, draft.message) for i in q.items if i.sku}
    rows = "".join(
        f"<tr><td>{escape(get(line.sku).title())}<small>Read from: <span dir='auto'>{escape(said.get(line.sku, ''))}</span></small></td>"
        f"<td>{line.qty:,}<small>{escape(line.unit)}</small></td>"
        f"<td>{b.grouped(line.net_price)}{f'<small>list {b.grouped(line.list_price)}</small>' if line.net_price < line.list_price else ''}</td>"
        f"<td>{b.grouped(line.amount)}</td></tr>" for line in draft.lines)
    heads = "".join(f'<th scope="col">{two(h)}</th>' for h in ("Description", "Quantity", "Unit price", "Amount"))
    table = (f"<table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>" if rows
             else '<div class="open">No line can be priced yet. The reply asks the buyer for what is missing.</div>')
    totals = ""
    if t:
        place = "Collection" if q.pickup else "Delivery, place not known yet" if t.delivery is None else f"Delivery to {q.zone}"
        fee = "not included" if t.delivery is None else "free" if t.delivery == 0 else b.grouped(t.delivery)
        label = "Total before delivery" if t.delivery is None else f"Total {b.currency['code']}"
        totals = (f'<table class="sum"><tbody><tr><td>Goods</td><td>{b.grouped(t.goods)}</td></tr><tr><td>{escape(place)}</td>'
                  f'<td>{fee}</td></tr><tr><td>{escape(b.tax_line())}</td><td>{b.grouped(t.tax)}</td></tr>'
                  f'<tr class="total"><td>{two(label, AR["Total"])}</td><td>{b.grouped(t.total)}</td></tr></tbody></table>')
    foot = []
    if q.company:
        foot.append(f"Buyer: <span dir='auto'>{escape(q.company)}</span>")
    if q.tax_id:
        foot.append(f"{escape(b.tax['id_name'])} {escape(q.tax_id)}")
    if draft.ready_on:
        foot.append(f"Ready {draft.ready_on.day} {draft.ready_on:%b %Y}")
    if draft.valid_until and rows:
        foot.append(f"Valid until {draft.valid_until.day} {draft.valid_until:%b %Y}")
    second = f'<div lang="ar" dir="rtl">{escape(b.called("ar"))}</div>' if arabic else ""
    to = two(q.zone, b.zone_name(q.zone, "ar")) if q.zone else ""
    return (f'<div class="slip"><div class="head"><div>{escape(b.called("en"))}</div>{second}</div>'
            f'<div class="meta"><div class="title">{two("Quotation")}</div>'
            f'<div>{draft.received.day} {draft.received:%b %Y}</div><div>{to}</div>'
            f'<div class="no">No. {number:04d}</div></div>{table}{totals}'
            f'{f"""<div class="foot">{"<br>".join(foot)}</div>""" if foot else ""}</div>')
