"""Opens the real app without a browser and uses it the way a coordinator would."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from arzquote.business import every, load

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def button(app, label):
    return next(b for b in app.button if b.label == label)


def drafted(example, customer=None):
    app = AppTest.from_file(APP, default_timeout=30).run()
    if customer:
        app.selectbox[0].select(customer).run()
    app.selectbox[1].select(example).run()
    button(app, "Draft the quote").click().run()
    assert not app.exception
    return app


def headers(app):
    return [h.value for h in app.header]


def test_a_clean_message_can_be_approved():
    app = drafted("A formal request with a TRN")
    assert "Ready for you to approve" in headers(app)
    app.text_input[0].input("Sana").run()
    button(app, "Approve reply").click().run()
    assert "Approved by Sana" in headers(app)


def test_credit_is_blocked_until_a_manager_ticks_the_box():
    app = drafted("Hinglish: gypsum board on credit")
    app.text_input[0].input("Sana").run()
    button(app, "Approve reply").click().run()
    assert app.error[0].value == "A manager has to approve this one."
    app.checkbox[0].check().run()
    button(app, "Approve reply").click().run()
    assert "Approved by Sana" in headers(app)


def test_an_empty_message_gets_a_hint_and_no_draft():
    app = AppTest.from_file(APP, default_timeout=30).run()
    button(app, "Draft the quote").click().run()
    assert app.info[0].value.startswith("Paste a message first") and "Quote" in headers(app)


def test_every_example_opens():
    for customer in every():
        for example in load(customer).samples:
            assert drafted(example, customer).header
