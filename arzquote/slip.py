"""The quote drawn as a bilingual quotation slip, the paper form it replaces on a UAE trader's desk."""

from __future__ import annotations

from html import escape

from .catalog import get
from .models import Draft
from .reply import EMIRATES_AR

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


def _money(value) -> str:
    return f"{value:,.2f}"


def _head(en: str, ar: str) -> str:
    return f'<th scope="col">{en}<span lang="ar" dir="rtl">{ar}</span></th>'


def render(draft: Draft, number: int) -> str:
    """Safe to show as HTML: everything the buyer wrote is escaped."""
    q, t = draft.inquiry, draft.totals
    said = {i.sku: i.said for i in q.items if i.sku}
    rows = "".join(
        f"<tr><td>{escape(get(line.sku).name['en'])}<small>Read from: <span dir='auto'>{escape(said.get(line.sku, ''))}</span></small></td>"
        f"<td>{line.qty:,}<small>{escape(line.unit)}</small></td>"
        f"<td>{_money(line.net_price)}{f'<small>list {_money(line.list_price)}</small>' if line.net_price < line.list_price else ''}</td>"
        f"<td>{_money(line.amount)}</td></tr>" for line in draft.lines)
    table = (f"<table><thead><tr>{_head('Description', 'البيان')}{_head('Quantity', 'الكمية')}{_head('Unit price', 'سعر الوحدة')}"
             f"{_head('Amount', 'المبلغ')}</tr></thead><tbody>{rows}</tbody></table>" if rows
             else '<div class="open">No line can be priced yet. The reply asks the buyer for what is missing.</div>')
    totals = ""
    if t:
        place = ("Collection" if q.pickup else "Delivery, place not known yet" if t.delivery is None
                 else f"Delivery to {q.emirate}")
        fee = "not included" if t.delivery is None else "free" if t.delivery == 0 else _money(t.delivery)
        label = "Total before delivery" if t.delivery is None else "Total AED"
        totals = (f'<table class="sum"><tbody><tr><td>Goods</td><td>{_money(t.goods)}</td></tr><tr><td>{escape(place)}</td>'
                  f'<td>{fee}</td></tr><tr><td>VAT 5%</td><td>{_money(t.vat)}</td></tr>'
                  f'<tr class="total"><td>{label} <span lang="ar">الإجمالي</span></td><td>{_money(t.total)}</td></tr></tbody></table>')
    buyer = []
    if q.company:
        buyer.append(f"Buyer: <span dir='auto'>{escape(q.company)}</span>")
    if q.trn:
        buyer.append(f"TRN {escape(q.trn)}")
    if draft.ready_on:
        buyer.append(f"Ready {draft.ready_on.day} {draft.ready_on:%b %Y}")
    if draft.valid_until and rows:
        buyer.append(f"Valid until {draft.valid_until.day} {draft.valid_until:%b %Y}")
    foot = f'<div class="foot">{"<br>".join(buyer)}</div>' if buyer else ""
    to = f' <span lang="ar" dir="rtl">{EMIRATES_AR[q.emirate]}</span>' if q.emirate else ""
    return (f'<div class="slip"><div class="head"><div>Marsa Dune Building Materials</div>'
            f'<div lang="ar" dir="rtl">مرسى ديون لمواد البناء</div></div>'
            f'<div class="meta"><div class="title">Quotation <span lang="ar" dir="rtl">عرض سعر</span></div>'
            f'<div>{draft.received.day} {draft.received:%b %Y}</div><div>{escape(q.emirate or "")}{to}</div>'
            f'<div class="no">No. {number:04d}</div></div>{table}{totals}{foot}</div>')
