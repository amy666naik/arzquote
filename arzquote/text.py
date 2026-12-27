"""Clean up a message and read its numbers, in English, Arabic and Hinglish."""

from __future__ import annotations

import re
from decimal import Decimal

ARABIC = re.compile(r"[\u0600-\u06FF]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# Arabic is typed with many spellings of the same letter, so fold them together.
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ـ": "",
                          "“": '"', "”": '"', "’": "'", "×": "x"})
_MARKS = re.compile(r"[\u064B-\u0652\u200e\u200f\u202a-\u202e]")

HINGLISH = {
    "bhai", "bhaiya", "sahab", "chahiye", "chaiye", "hai", "hain", "ka", "ke", "ki", "ko", "aur", "kya", "me",
    "mein", "se", "pe", "par", "wala", "wale", "wali", "tak", "kal", "aaj", "parso", "bhejo", "bhej", "bhejna",
    "karo", "kar", "do", "dena", "lenge", "lunga", "khud", "bori", "rate", "jaldi", "kitna", "kitne", "milega",
    "raha", "hu", "hoon", "nahi", "abhi", "sariya", "wo", "ye", "yeh", "gaya", "saath", "sau", "hazaar",
}

HI_NUMBERS = {
    "ek": 1, "aik": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "chay": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "dus": 10, "gyarah": 11, "barah": 12, "terah": 13,
    "chaudah": 14, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18, "unnees": 19, "bees": 20, "pachees": 25,
    "pachis": 25, "tees": 30, "chalis": 40, "chaalis": 40, "pachaas": 50, "pachas": 50, "sattar": 70, "assi": 80,
    "nabbe": 90, "dedh": Decimal("1.5"), "dhai": Decimal("2.5"), "aadha": Decimal("0.5"), "adha": Decimal("0.5"),
    "sau": 100, "hazaar": 1000, "hazar": 1000, "lakh": 100000,
}
EN_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "half": Decimal("0.5"), "hundred": 100, "thousand": 1000,
}
AR_NUMBERS = {
    "واحد": 1, "واحده": 1, "اثنين": 2, "ثنين": 2, "ثلاثه": 3, "ثلاث": 3, "اربعه": 4, "اربع": 4, "خمسه": 5, "خمس": 5,
    "سته": 6, "ست": 6, "سبعه": 7, "سبع": 7, "ثمانيه": 8, "ثمان": 8, "تسعه": 9, "تسع": 9, "عشره": 10, "عشر": 10,
    "عشرين": 20, "ثلاثين": 30, "اربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70, "ثمانين": 80, "تسعين": 90,
    "ميه": 100, "مئه": 100, "مائه": 100, "ميتين": 200, "مئتين": 200, "مائتين": 200, "ثلاثميه": 300, "اربعميه": 400,
    "خمسميه": 500, "ستميه": 600, "سبعميه": 700, "ثمانميه": 800, "تسعميه": 900, "الف": 1000, "الفين": 2000,
    "الاف": 1000, "نص": Decimal("0.5"), "نصف": Decimal("0.5"), "ربع": Decimal("0.25"),
}
_SCALES = {"sau", "hazaar", "hazar", "lakh", "hundred", "thousand", "ميه", "مئه", "مائه", "الف", "الاف"}
# Arabic folds "two" into the noun: طنين is "two tons".
AR_PAIRS = {"طنين": "طن", "لفتين": "لفه", "كيسين": "كيس", "رولين": "رول", "درامين": "درام", "كرتونين": "كرتون",
            "لوحين": "لوح", "حبتين": "حبه", "قطعتين": "قطعه", "درزنين": "درزن"}

# What buyers call each unit. "count" means single pieces, whatever the word.
UNITS: dict[str, tuple[str, ...]] = {
    "bag": ("bags", "bag", "bori", "boriya", "boriyan", "katta", "كيس", "اكياس", "packets", "packet", "pkts", "pkt"),
    "count": ("pieces", "piece", "pcs", "pc", "nos", "sheets", "sheet", "boards", "panels", "lengths", "length",
              "bars", "units", "لوح", "الواح", "حبه", "حبات", "قطعه", "قطع", "شيت", "طول", "اطوال"),
    "kg": ("kgs", "kg", "kilo", "كيلو", "كجم"),
    "ton": ("tonnes", "tonne", "tons", "ton", "mt", "طن", "اطنان"),
    "sqm": ("sqm", "sq m", "sq meter", "sq metre", "square meters", "square metres", "m2", "متر مربع"),
    "m": ("meters", "metres", "meter", "metre", "mtr", "متر", "امتار"),
    "litre": ("litres", "liters", "litre", "liter", "ltrs", "ltr", "l", "لتر"),
    "drum": ("drums", "drum", "buckets", "bucket", "balti", "درام", "درامات", "سطل"),
    "roll": ("rolls", "roll", "رولات", "رول"),
    "coil": ("coils", "coil", "bundles", "bundle", "لفه", "لفات", "بندل"),
    "dozen": ("dozens", "dozen", "darjan", "درزن", "دزينه"),
    "pair": ("pairs", "pair", "jodi", "زوج", "جوز"),
    "carton": ("cartons", "carton", "ctn", "ctns", "peti", "كرتون", "كراتين"),
}
UNIT_OF = {word: unit for unit, words in UNITS.items() for word in words}
UNIT_WORDS = "|".join(re.escape(w) for w in sorted(UNIT_OF, key=len, reverse=True))


def normalise(text: str) -> str:
    """Lower-case, Western digits, one spelling per Arabic letter, no thousands commas."""
    text = _MARKS.sub("", text).translate(_DIGITS).translate(_LETTERS).lower()
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def detect_language(text: str) -> str:
    """'ar' for Arabic script, 'hi' for Hindi or Urdu in Latin letters, otherwise 'en'."""
    letters = [c for c in text if c.isalpha()]
    if letters and sum(bool(ARABIC.match(c)) for c in letters) / len(letters) > 0.4:
        return "ar"
    words = re.findall(r"[a-z']+", text.lower())
    hits = {w for w in words if w in HINGLISH} - {"me", "do", "par", "rate", "ki"}
    return "hi" if len(hits) >= 2 or (hits and len(words) <= 8) else "en"


def words_to_digits(text: str, lang: str) -> str:
    """Rewrite number words as digits: 'dhai sau' -> '250', 'ميه وخمسين' -> '150'. Expects normalised text."""
    if lang == "ar":
        table = AR_NUMBERS
        text = _open_up_arabic(text)
    elif lang == "hi":
        table = {**EN_NUMBERS, **HI_NUMBERS}
        # "do" is both "two" and "give". It is a number only before a unit or a bigger number.
        text = re.sub(rf"\bdo\b(?! (?:sau|hazaar|hazar|lakh|{UNIT_WORDS})\b)", "give", text)
    else:
        table = EN_NUMBERS

    out: list[str] = []
    run: list[str] = []

    def flush(next_word: str = "") -> None:
        if run:
            # A lone "one" or "two" is often not a quantity ("one more thing"), so it needs a unit after it.
            lone = len(run) == 1 and run[0] in EN_NUMBERS and run[0] not in _SCALES and next_word not in UNIT_OF
            out.append(run[0] if lone else _plain(_combine(run, table)))
            run.clear()

    for line in text.split("\n"):
        for token in line.split():
            word = token.rstrip(".,:;!?؟،")
            tail = token[len(word):]
            joined = lang == "ar" and word.startswith("و") and word not in table and word[1:] in table
            if joined and run:                   # "ميه وخمسين" is one number
                run.append(word[1:])
            elif joined:                         # "وخمسين كيس" starts the next item
                out.append("و")
                run.append(word[1:])
            elif word in table:
                run.append(word)
            else:
                flush(word)
                out.append(token)
                continue
            if tail:
                flush()
                out[-1] += tail
        flush()
        out.append("\n")
    return re.sub(r" *\n *", "\n", " ".join(out)).strip()


def _open_up_arabic(text: str) -> str:
    """Split what Arabic writes as one word: 'طنين' -> '2 طن', 'طن واحد' -> '1 طن', 'و100' -> 'و 100'."""
    text = re.sub(r"(?<!\w)و\s+(?=[\u0600-\u06FF])", "و", text)
    text = re.sub(r"(?<!\w)و(?=\d)", "و ", text)
    for pair, one in AR_PAIRS.items():
        text = re.sub(rf"(?<!\w)(و?){pair}(?!\w)", rf"\g<1> 2 {one}", text)
    return re.sub(rf"(?<!\w)(و?)({UNIT_WORDS}) واحده?(?!\w)", r"\g<1> 1 \g<2>", text)


def _combine(run: list[str], table: dict) -> Decimal:
    total, current = Decimal(0), None
    for word in run:
        value = Decimal(table[word])
        if word in _SCALES:
            current = (current if current is not None else Decimal(1)) * value
            if value >= 1000:
                total, current = total + current, None
        else:
            current = (current or Decimal(0)) + value
    return total + (current or Decimal(0))


def _plain(value: Decimal) -> str:
    return format(value.normalize(), "f")


def for_checking(text: str) -> str:
    """Normalised text with "two hundred and fifty" kept together as one number."""
    return re.sub(r"\b(hundred|thousand) and\b", r"\1", normalise(text))


def numbers_in(text: str) -> set[Decimal]:
    """Every number the message contains, written as digits or words. Used to catch invented figures, so it reads
    generously: Latin text is tried as both English and Hinglish."""
    clean = for_checking(text)
    found = {Decimal(n) * 1000 for n in re.findall(r"(\d+(?:\.\d+)?) ?k\b", clean)}
    if re.search(rf"\ban? (?:{UNIT_WORDS})\b", clean):              # "a dozen helmets"
        found |= {Decimal(1), Decimal(12)} if re.search(r"\ba dozen\b", clean) else {Decimal(1)}
    for lang in (["ar"] if ARABIC.search(clean) else []) + ["en", "hi"]:
        converted = words_to_digits(clean, lang)
        found |= {Decimal(n) for n in re.findall(r"\d+(?:\.\d+)?", converted)}
        found |= {Decimal(EN_NUMBERS[w]) for w in re.findall(r"[a-z]+", converted) if w in EN_NUMBERS}   # "thirty helmets"
    if re.search(r"dozen|darjan|درزن|دزينه", clean):                 # "two dozen" may be read as 2 dozen or as 24
        found |= {n * 12 for n in found}
    return found


def has_word(text: str, phrase: str) -> re.Match | None:
    """Find a phrase as whole words. Arabic words may carry و (and), ل (to), ب (with) or ال (the) in front."""
    if ARABIC.search(phrase):
        forms = [re.escape(phrase)]
        if phrase.startswith("ال"):
            forms.append("لل" + re.escape(phrase[2:]))
        else:
            forms.append("ال" + re.escape(phrase))
        return re.search(rf"(?<!\w)[ولبف]?(?:{'|'.join(forms)})(?!\w)", text)
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}s?(?![a-z0-9])", text)
