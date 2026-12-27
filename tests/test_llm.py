"""The model side, tested with a stand-in endpoint. What matters is what happens when the model gets it wrong."""

import httpx

from arzquote.pipeline import make_draft

from .conftest import MONDAY

GOOD = {"intent": "quote", "language": "en", "items": [{"said": "opc cement", "sku": "CEM-OPC-50", "qty": 100, "unit": "bag"}],
        "emirate": "Dubai", "pickup": False}
MESSAGE = "100 bags opc cement to deira"


def codes(draft):
    return {f.code for f in draft.flags}


def test_a_good_answer_is_priced_by_our_code(fake_model):
    settings, client, seen = fake_model(GOOD)
    draft = make_draft(MESSAGE, MONDAY, settings, client)
    assert draft.read_by == "fake-model" and draft.status == "ready" and str(draft.totals.total) == "1680.00"
    assert draft.tokens_in == 900 and "Monday 2027-01-11 (today)" in seen[0]["messages"][1]["content"]
    assert "14.50" not in str(seen)                                  # the model is never shown a price


def test_a_broken_answer_gets_one_chance_to_be_fixed(fake_model):
    settings, client, seen = fake_model("Sure! Here you go.", GOOD)
    assert make_draft(MESSAGE, MONDAY, settings, client).read_by == "fake-model"
    assert len(seen) == 2 and "did not match" in seen[1]["messages"][-1]["content"]


def test_an_invented_product_is_refused_and_the_rules_take_over(fake_model):
    bad = {**GOOD, "items": [{"said": "cement", "sku": "CEM-GOLD-99", "qty": 100, "unit": "bag"}]}
    settings, client, _ = fake_model(bad)
    draft = make_draft(MESSAGE, MONDAY, settings, client)
    assert draft.read_by == "rules (model unavailable)" and "fallback" in codes(draft)
    assert draft.lines[0].sku == "CEM-OPC-50"


def test_an_invented_quantity_is_removed_and_the_buyer_is_asked(fake_model):
    bad = {**GOOD, "items": [{"said": "opc cement", "sku": "CEM-OPC-50", "qty": 500, "unit": "bag"}]}
    settings, client, _ = fake_model(bad)
    draft = make_draft(MESSAGE, MONDAY, settings, client)
    assert not draft.lines and draft.status == "check" and {"invented_qty", "unused_number"} <= codes(draft)


def test_invented_tax_number_and_company_are_removed(fake_model):
    settings, client, _ = fake_model({**GOOD, "trn": "100999999999999", "company": "Emaar Properties"})
    draft = make_draft(MESSAGE, MONDAY, settings, client)
    assert draft.inquiry.tax_id is None and draft.inquiry.company is None
    assert {"invented_tax_id", "invented_company"} <= codes(draft)


def test_a_wrong_emirate_is_caught_by_our_own_list(fake_model):
    settings, client, _ = fake_model({**GOOD, "emirate": "Sharjah"})
    assert "place_differs" in codes(make_draft(MESSAGE, MONDAY, settings, client))


def test_a_single_suggestion_is_treated_as_the_answer(fake_model):
    only = {**GOOD, "items": [{"said": "ppr", "sku": None, "candidates": ["PPR-25-PN20"], "qty": 30, "unit": None}]}
    settings, client, _ = fake_model(only)
    draft = make_draft("30 PPR pipe to deira", MONDAY, settings, client)
    assert draft.lines[0].sku == "PPR-25-PN20" and not draft.questions


def test_a_place_the_model_missed_comes_from_our_list(fake_model):
    settings, client, _ = fake_model({**GOOD, "emirate": None})
    draft = make_draft("100 bags opc cement, Al Ain", MONDAY, settings, client)
    assert draft.inquiry.zone == "Abu Dhabi" and "place_filled" in codes(draft) and not draft.questions


def test_the_model_is_told_what_buyers_call_things(fake_model):
    settings, client, seen = fake_model(GOOD)
    make_draft(MESSAGE, MONDAY, settings, client)
    prompt = seen[0]["messages"][1]["content"]
    assert "غراء سيراميك" in prompt and "sariya" in prompt and "TAD-C2-20" in prompt


def test_a_busy_endpoint_is_tried_again(fake_model):
    settings, client, seen = fake_model(httpx.Response(429, json={"error": {"message": "slow down"}}), GOOD)
    assert make_draft(MESSAGE, MONDAY, settings, client).read_by == "fake-model" and len(seen) == 2


def test_an_endpoint_without_schemas_still_works(fake_model):
    settings, client, seen = fake_model(httpx.Response(400, json={"error": {"message": "no schemas here"}}), GOOD)
    assert make_draft(MESSAGE, MONDAY, settings, client).read_by == "fake-model"
    assert seen[1]["response_format"] == {"type": "json_object"}


def test_when_the_model_is_down_the_desk_keeps_working(fake_model):
    settings, client, _ = fake_model(httpx.Response(401, json={"error": {"message": "bad key"}}))
    draft = make_draft(MESSAGE, MONDAY, settings, client)
    assert draft.lines and any("bad key" in f.text for f in draft.flags)
