from decimal import Decimal as D

import pytest

from arzquote import business
from arzquote.extract_llm import prompt, schema

from .conftest import MONDAY


def test_money_is_written_the_way_the_customer_writes_it():
    dubai = business.load("dubai-building")
    assert dubai.cash(D("125000")) == "AED 125,000.00" and dubai.cash(D("1250"), "ar") == "1,250.00 درهم"


@pytest.mark.parametrize("value, text", [("950", "950.00"), ("1250.5", "1,250.50"), ("125000", "1,25,000.00"),
                                         ("12345678.9", "1,23,45,678.90"), ("-4448", "-4,448.00")])
def test_indian_grouping(value, text):
    b = business.load("dubai-building")
    indian = business.Business(**{**b.__dict__, "currency": {"code": "INR", "prefix": "₹", "grouping": "indian", "words": ["rs"]}})
    assert indian.grouped(D(value)) == text


def test_tax_is_named_in_the_reply_language():
    dubai = business.load("dubai-building")
    assert dubai.tax_line() == "VAT 5%" and dubai.tax_line("ar") == "ضريبة القيمة المضافة 5%"


def test_the_choice_of_business_ends_with_the_block(monkeypatch):
    assert business.current().key == business.DEFAULT
    with business.use("dubai-building") as chosen:
        assert business.current() is chosen
    with pytest.raises(KeyError):
        business.load("../secrets")
    monkeypatch.setenv("BUSINESS", "dubai-building")
    assert business.current().key == "dubai-building"


def test_the_model_hears_the_customers_own_words():
    fields = schema()["properties"]
    assert "emirate" in fields and "trn" in fields and "zone" not in fields
    system = prompt("hello", MONDAY)[0]["content"]
    assert "a building-materials trader in Dubai" in system and "{" not in system
