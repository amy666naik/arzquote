"""Opens the real app without a browser and uses it the way a coordinator would."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def button(app, label):
    return next(b for b in app.button if b.label == label)


def drafted(example):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.selectbox[0].select(example).run()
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


def test_every_example_opens():
    app = AppTest.from_file(APP, default_timeout=30).run()
    for example in app.selectbox[0].options:
        assert drafted(example).header
