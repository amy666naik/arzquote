from decimal import Decimal

import pytest

from arzquote.text import detect_language, normalise, numbers_in, words_to_digits


@pytest.mark.parametrize("lang, text, expected", [
    ("hi", "do sau piece aur pachaas hara", "200 piece aur 50 hara"),
    ("hi", "dhai sau sheet", "250 sheet"),
    ("hi", "dedh sau", "150"),
    ("hi", "ek hazaar do sau", "1200"),
    ("hi", "best price do", "best price give"),
    ("en", "two hundred bags and one more thing", "200 bags and one more thing"),
    ("ar", "ميتين طابوقة وخمسين كيس", "200 طابوقه و 50 كيس"),
    ("ar", "مية وخمسين خوذة", "150 خوذه"),
    ("ar", "طنين حديد وطن واحد", "2 طن حديد و 1 طن"),
    ("ar", "ثلاثة الاف", "3000"),
])
def test_number_words_become_digits(lang, text, expected):
    assert words_to_digits(normalise(text), lang) == expected


def test_arabic_and_urdu_digits_and_commas():
    assert normalise("٢٥٠ و ۱۰۰ and 2,500") == "250 و 100 and 2500"


@pytest.mark.parametrize("text, lang", [
    ("Pls quote 200 bags", "en"), ("كم سعر الاسمنت", "ar"), ("bhai 200 bori cement chahiye", "hi"),
    ("Do you deliver to Ajman?", "en"),
])
def test_language(text, lang):
    assert detect_language(text) == lang


def test_numbers_in_accepts_every_way_of_writing_a_quantity():
    assert Decimal(250) in numbers_in("Two hundred and fifty bags")
    assert Decimal(5000) in numbers_in("5k pcs")
    assert Decimal(30) in numbers_in("thirty helmets")
    assert Decimal(12) in numbers_in("a dozen helmets")
    assert Decimal(150) in numbers_in("مية وخمسين خوذة")
    assert numbers_in("cement rate?") == set()
