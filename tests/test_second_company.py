"""The Bengaluru IT dealer was added with data files only. These figures were worked out by hand."""

from decimal import Decimal as D

from arzquote.business import use
from arzquote.extract_llm import prompt, schema
from arzquote.pipeline import make_draft
from arzquote.slip import render

from .conftest import MONDAY

IT = "bengaluru-it"


def test_rupees_gst_and_indian_grouping():
    # list 87,000 + 1,900 = 88,900, so 2% off: 8,526.00 and 186.20. Goods 87,122; free delivery; GST 15,681.96
    draft = make_draft("Need 10 monitors 24 inch and 10 HDMI cables in Whitefield", MONDAY, business=IT)
    assert [line.net_price for line in draft.lines] == [D("8526.00"), D("186.20")]
    assert (draft.totals.delivery, draft.totals.tax, draft.totals.total) == (0, D("15681.96"), D("102803.96"))
    assert "GST 18%: ₹15,681.96" in draft.reply and "Total: ₹1,02,803.96" in draft.reply
    assert draft.reply.endswith("Tamarind Monsoon IT Supplies") and "AED" not in draft.reply


def test_the_buyer_is_asked_for_a_city():
    draft = make_draft("SSD ka rate kya hai bhai", MONDAY, business=IT)
    assert [q.code for q in draft.questions] == ["which", "qty", "place"]
    assert "512 GB ya 1 TB" in draft.reply and "(city aur area)" in draft.reply


def test_a_gst_number_is_read_and_checked():
    message = "20 routers to Pune\nBlue Kettle Software Pvt Ltd\nGSTIN 29ABCDE1234F1Z5"
    inquiry = make_draft(message, MONDAY, business=IT).inquiry
    assert inquiry.tax_id == "29ABCDE1234F1Z5" and inquiry.company == "Blue Kettle Software Pvt Ltd"


def test_the_model_hears_about_this_company_only():
    with use(IT):
        fields, text = schema()["properties"], str(prompt("hello", MONDAY))
    assert "city" in fields and "gstin" in fields and "emirate" not in fields
    assert "an IT supplies dealer in Bengaluru" in text and "cement" not in text and "Dubai" not in text


def test_the_slip_shows_the_buyers_own_word():
    # the rules reader swaps the Hindi "do" (give) for "give" so that it isn't read as two
    for message in ("40 wired mouse ka best price do, Pune", "40 wired mouse ka best price give karo, Pune"):
        word = "do" if " do," in message else "give"
        with use(IT):
            assert f"40 wired mouse ka best price {word}" in render(make_draft(message, MONDAY, business=IT), 1)
