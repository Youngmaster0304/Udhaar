"""Voice parser: transcript -> intent + customer + amount + safety decision.

Design rules:
* Never guess. Missing or ambiguous values return a clarification.
* Devanagari is transliterated to Roman before matching, so both scripts work.
* Amounts come from spoken Hindi/Hinglish/English number words and digits.
* Customer names use folded spelling + a phonetic fallback, ignoring "ji".
* Top STT alternatives are compared; different amounts force a clarification.

The module is pure (no DB), so it is easy to unit-test and swap.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Iterable, Optional

# ---------------------------------------------------------------------------
# Script normalisation
# ---------------------------------------------------------------------------

DEVANAGARI_MAP = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri",
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l",
    "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri",
    "ं": "n", "ँ": "n", "ः": "h", "्": "", "़": "",
    "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
    "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
    "।": " ", "₹": " ",
}


_CONSONANTS = set("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ")
_VOWEL_SIGNS = set("ािीुूेैोौृ")


def to_roman(text: str) -> str:
    """Rough Devanagari -> Roman transliteration (good enough for names/numbers)."""
    out: list[str] = []
    for index, ch in enumerate(text):
        out.append(DEVANAGARI_MAP.get(ch, ch))
        if ch in _CONSONANTS:
            nxt = text[index + 1] if index + 1 < len(text) else ""
            # Add the inherent "a" only when another consonant follows.
            if nxt and nxt in _CONSONANTS:
                out.append("a")
    return "".join(out)


def _canon(word: str) -> str:
    """Fold common Hindi spelling variants to one canonical key."""
    w = word.lower().strip(".,!?;:\"'()[]{}")
    w = w.replace("aa", "a").replace("ee", "i").replace("oo", "u")
    w = w.replace("chch", "ch").replace("chh", "ch")
    w = w.replace("ph", "f")
    w = re.sub(r"([aeiou])\1+", r"\1", w)
    return w


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"\s+", text.strip()) if t]


# ---------------------------------------------------------------------------
# Number words (raw spellings are canonicalised on load)
# ---------------------------------------------------------------------------

_RAW_SMALL = {
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4,
    "panch": 5, "paanch": 5, "chhe": 6, "chah": 6, "chhah": 6, "che": 6,
    "saat": 7, "sat": 7, "aath": 8, "ath": 8, "nau": 9, "das": 10,
    "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14, "pandrah": 15,
    "solah": 16, "satrah": 17, "atharah": 18, "unnis": 19,
    "bees": 20, "ikees": 21, "ikis": 21, "bais": 22, "teis": 23,
    "chaubees": 24, "chaubis": 24, "pachees": 25, "pachis": 25,
    "chhabbees": 26, "chhabis": 26, "sattais": 27, "atthais": 28,
    "untees": 29, "untis": 29, "tees": 30, "tis": 30, "ikattis": 31,
    "battis": 32, "taintis": 33, "chauntis": 34, "paintis": 35,
    "chhattis": 36, "sainis": 37, "saintis": 37, "adtis": 38,
    "untalis": 39, "chalis": 40, "iktalis": 41, "bayalis": 42,
    "taintalis": 43, "chavalis": 44, "paintalis": 45, "chhiyalis": 46,
    "sainatalis": 47, "adtalis": 48, "unchas": 49,
    "pachas": 50, "pachchas": 50, "ikyavan": 51, "bavan": 52,
    "tirpan": 53, "chauvan": 54, "pachpan": 55, "chhappan": 56,
    "sattavan": 57, "atthavan": 58, "unsath": 59, "saath": 60, "sath": 60,
    "iksath": 61, "basath": 62, "tirsath": 63, "chausath": 64,
    "pansath": 65, "chhiyasath": 66, "sadsath": 67, "arsath": 68,
    "unhattar": 69, "sattar": 70, "ikhattar": 71, "bahattar": 72,
    "tihattar": 73, "chauhattar": 74, "pachhattar": 75, "chhihattar": 76,
    "sattattar": 77, "atthattar": 78, "unasi": 79, "assi": 80,
    "ikyasi": 81, "bayasi": 82, "tirasi": 83, "chaurasi": 84,
    "panchasi": 85, "chhiyasi": 86, "sattasi": 87, "atthasi": 88,
    "navasi": 89, "nabbe": 90, "ikyanve": 91, "banve": 92,
    "tiranve": 93, "chauranve": 94, "panchanve": 95, "chhiyanve": 96,
    "sattanve": 97, "atthanve": 98, "ninanve": 99,
}
SMALL = {_canon(k): v for k, v in _RAW_SMALL.items()}

EN_UNITS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9,
}
EN_TENS = {
    "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
ALL_NUMBER_WORDS = set(SMALL) | set(EN_UNITS) | set(EN_TENS) | {
    "sau", "so", "hazar", "thousand", "dedh", "dhai", "sade", "sava", "sawa",
    "k", "hundred", "rupees", "rupee", "rupaye", "rs",
}


def _value(word: str) -> Optional[int]:
    return SMALL.get(_canon(word))


def _extract_numbers(canonical: str) -> tuple[list[int], str]:
    """Consume numeric phrases in priority order. Returns (values, leftover)."""
    found: list[int] = []
    text = canonical

    def consume(pattern: str, fn) -> None:
        nonlocal text

        def repl(match: re.Match) -> str:
            try:
                value = fn(match)
            except (KeyError, ValueError, TypeError):
                return match.group(0)
            if value is None:
                return match.group(0)
            found.append(int(round(value)))
            return " "

        text = re.sub(pattern, repl, text)

    # "four fifty" -> 450, "one twenty" -> 120
    consume(
        r"\b(one|two|three|four|five|six|seven|eight|nine)\s+"
        r"(ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b",
        lambda m: EN_UNITS[m.group(1)] * 100 + EN_TENS[m.group(2)],
    )
    # dedh / dhai + hundred or thousand
    def half(match: re.Match) -> Optional[int]:
        base = 1.5 if match.group(1) == "dedh" else 2.5
        mult = 1000 if match.group(2).startswith("hazar") else 100
        return base * mult

    consume(r"\b(dedh|dhai)\s+(sau|so|hazar)\b", half)

    # saade teen sau -> 350 (per the product brief), saade do hazar -> 2500
    def saade(match: re.Match) -> Optional[int]:
        unit = _value(match.group(2))
        if unit is None:
            return None
        mult = 1000 if match.group(3).startswith("hazar") else 100
        return (unit + 0.5) * mult

    consume(r"\b(sade)\s+([a-z]+)\s+(sau|so|hazar)\b", saade)

    # sava do sau -> 225
    def sava(match: re.Match) -> Optional[int]:
        unit = _value(match.group(2))
        if unit is None:
            return None
        return (unit + 0.25) * 100

    consume(r"\b(sava|sawa)\s+([a-z]+)\s+(sau|so)\b", sava)

    # 2k, 1.5 hazar, 3 thousand
    consume(
        r"\b(\d+(?:\.\d+)?)\s*(k|hazar|thousand)\b",
        lambda m: float(m.group(1)) * 1000,
    )

    # char so pachas -> 450
    def hundreds_plus(match: re.Match) -> Optional[int]:
        base = _value(match.group(1))
        extra = _value(match.group(3))
        if base is None or extra is None:
            return None
        return base * 100 + extra

    consume(r"\b([a-z]+)\s+(sau|so)\s+([a-z]+)\b", hundreds_plus)

    # char sau -> 400
    def hundreds(match: re.Match) -> Optional[int]:
        base = _value(match.group(1))
        return None if base is None else base * 100

    consume(r"\b([a-z]+)\s+(sau|so)\b", hundreds)

    # do hazar pachas -> 2050
    def thousands_plus(match: re.Match) -> Optional[int]:
        base = _value(match.group(1))
        extra = _value(match.group(3))
        if base is None or extra is None:
            return None
        return base * 1000 + extra

    consume(r"\b([a-z]+)\s+(hazar)\s+([a-z]+)\b", thousands_plus)

    # do hazar -> 2000
    def thousands(match: re.Match) -> Optional[int]:
        base = _value(match.group(1))
        return None if base is None else base * 1000

    consume(r"\b([a-z]+)\s+(hazar)\b", thousands)

    # 12 sau -> 1200 (digits mixed with a Hindi multiplier)
    consume(r"\b(\d+)\s+(sau|so)\b", lambda m: int(m.group(1)) * 100)

    # Digits (with optional thousands separators)
    consume(r"\b(\d{1,3}(?:,\d{3})+|\d+)\b", lambda m: int(m.group(1).replace(",", "")))

    # Bare "sau" -> 100
    consume(r"\b(sau|so)\b", lambda m: 100)

    # Bare English tens: "fifty"
    consume(r"\b(ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b",
            lambda m: EN_TENS[m.group(1)])

    # Bare Hindi numbers: "pachas". "do" alone is usually the verb "give", so
    # it only counts inside a phrase such as "do sau".
    def bare_number(match: re.Match) -> Optional[int]:
        word = _canon(match.group(1))
        if word == "do":
            return None
        return SMALL.get(word)

    consume(r"\b([a-z]+)\b", bare_number)

    return found, text


def extract_amount(text: str) -> tuple[Optional[int], list[int]]:
    """Return (single amount or None, all distinct amounts found)."""
    roman = to_roman(text).lower()
    canonical = " ".join(_canon(t) for t in _tokens(roman))
    values, _ = _extract_numbers(canonical)
    distinct = sorted(set(v for v in values if 0 < v <= 10_000_000))
    if len(distinct) == 1:
        return distinct[0], distinct
    return None, distinct


# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------

INTENT_PHRASES = {
    "undo": ["undo", "hatao", "hatado", "cancel", "galat", "delete", "radd",
             "wapas lo", "wapas karo", "undo karo"],
    "daily_summary": ["summary", "aaj ka hisab", "aaj ka hisaab", "aaj kitna",
                      "aaj ka total", "din ka hisab", "din ka hisaab",
                      "total aaj", "daily report", "aaj ka report"],
    "balance_query": ["balance", "kitna baaki", "kitna baki", "kitne baaki",
                      "kitna dena", "kitna hai", "kitna udhar", "udhar kitna",
                      "hisaab batao", "hisab batao", "baaki batao", "baki batao",
                      "khata batao"],
    "send_reminder": ["reminder", "yaad dila", "yaad kar", "message bhej",
                      "msg bhej", "whatsapp", "wapas maang", "paisa maang"],
    "record_payment": ["payment", "paid", "jama", "jamaa", "chuka", "chukaya",
                       "bhugtan", "vasool", "vasuli", "received", "de diya",
                       "de diye", "de di", "diya", "diye", "bhara", "jama kiya"],
    "add_credit": ["udhar", "udhaar", "credit", "khata", "likh", "likho",
                   "likh do", "chadha", "chadha do", "udhar likh",
                   "note", "write", "record", "entry", "add", "jot"],
}


def _contains(text: str, phrases: Iterable[str]) -> bool:
    for phrase in phrases:
        if re.search(rf"\b{re.escape(phrase)}\b", text):
            return True
    return False


def detect_intent(text: str) -> Optional[str]:
    """Priority order prevents 'kitna udhar' being read as a new credit."""
    roman = to_roman(text).lower()
    roman = re.sub(r"[₹,।!?;:\"']", " ", roman)
    if _contains(roman, INTENT_PHRASES["undo"]):
        return "undo"
    if _contains(roman, INTENT_PHRASES["daily_summary"]):
        return "daily_summary"
    if _contains(roman, INTENT_PHRASES["balance_query"]):
        return "balance_query"
    if _contains(roman, INTENT_PHRASES["send_reminder"]):
        return "send_reminder"
    # Specific payment words win over the generic "diya".
    if _contains(roman, ["payment", "paid", "jama", "jamaa", "chuka", "chukaya",
                         "bhugtan", "vasool", "vasuli", "received", "jama kiya"]):
        return "record_payment"
    # "udhar" + "diya" means credit was given, not a payment.
    if _contains(roman, INTENT_PHRASES["add_credit"]):
        return "add_credit"
    if _contains(roman, ["diya", "diye", "de diya", "de diye", "de di", "bhara"]):
        return "record_payment"
    return None


# ---------------------------------------------------------------------------
# Language
# ---------------------------------------------------------------------------

HINDI_MARKERS = {
    "udhar", "udhaar", "kitna", "kitne", "diya", "diye", "jama", "jamaa",
    "baaki", "baki", "hisab", "hisaab", "aaj", "ko", "ne", "ka", "ki", "ke",
    "hai", "hain", "bolo", "boliye", "likh", "likho", "chadha", "wapas",
    "bhej", "bhejo", "yaad", "hatao", "galat", "karo", "kar", "nahi", "haan",
    "paisa", "rupaye", "bhara", "chuka", "dedh", "dhai", "sade", "sau",
}


def detect_lang(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    words = [w.lower() for w in re.findall(r"[a-zA-Z]+", text)]
    if any(w in HINDI_MARKERS for w in words):
        return "hi"
    return "en"


# ---------------------------------------------------------------------------
# Customer matching
# ---------------------------------------------------------------------------

TITLES = {"ji", "bhai", "bhaiya", "ben", "kaka", "sir", "madam", "sahab", "saab"}

STOPWORDS = set(TITLES) | {
    "ko", "ne", "se", "ka", "ki", "ke", "mein", "me", "par", "aur", "and",
    "the", "please", "plz", "rupees", "rupee", "rupe", "rupay", "rupaye",
    "rs", "inr", "amount", "wala", "wali",
    "hello", "hi", "hey", "write", "note", "record", "entry", "add", "jot",
    "of", "to", "for", "a", "an", "kindly", "make", "create", "down",
    "uska", "uski", "unka", "unki", "iska", "iski", "mera", "meri", "aaj",
    "kal", "abhi", "thoda", "bahut", "ek", "do", "hai", "hain", "tha", "thi",
    "nahi", "haan", "bolo", "boliye", "karo", "kar", "de", "dena", "diya",
    "diye", "udhar", "udhaar", "credit", "khata", "likh", "likho", "chadha",
    "payment", "paid", "jama", "jamaa", "chuka", "chukaya", "bhugtan",
    "vasool", "vasuli", "received", "balance", "kitna", "kitne", "baaki",
    "baki", "hisab", "hisaab", "batao", "bata", "summary", "total", "report",
    "reminder", "yaad", "message", "msg", "bhej", "bhejo", "whatsapp",
    "undo", "hatao", "hatado", "cancel", "galat", "delete", "radd", "wapas",
    "paisa", "paisaa", "ke", "ki", "ka", "kiya", "kiye", "karna", "karke",
    "hua", "hui", "hue", "huye", "gaya", "gayi", "gaye", "aaya", "aayi",
    "aaye", "liya", "liye", "li", "le", "lena", "di", "dena", "bata",
    "jaldi", "ab", "phir", "entry", "likhna", "bolna", "sunai", "diya",
} | ALL_NUMBER_WORDS


def _fold(name: str) -> str:
    """Spelling fold used for names: sh/s, ph/f, v/w, z/j, aa/a, ee/i, oo/u."""
    s = _canon(to_roman(name))
    s = re.sub(r"[^a-z]", "", s)
    s = s.replace("sh", "s").replace("ph", "f").replace("v", "w")
    s = s.replace("z", "j").replace("x", "ks").replace("q", "k")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s


def _skeleton(name: str) -> str:
    return re.sub(r"[aeiou]", "", _fold(name))


def name_score(query: str, name: str) -> float:
    q = _fold(query)
    n = _fold(name)
    if not q or not n:
        return 0.0
    if q == n:
        return 1.0
    base = SequenceMatcher(None, q, n).ratio()
    if base < 0.72:
        return base
    phonetic = SequenceMatcher(None, _skeleton(q), _skeleton(n)).ratio()
    return max(base, min(0.95, phonetic * 0.95))


@dataclass
class CustomerRecord:
    id: int
    name: str
    name_hi: Optional[str] = None


def _name_queries(text: str) -> list[str]:
    roman = to_roman(text)
    tokens = []
    for raw in re.findall(r"[a-zA-Z]+", roman):
        token = raw.lower()
        # "Sharmaji" and "Rameshbhai" -> strip an attached honorific.
        for title in TITLES:
            if token.endswith(title) and len(token) > len(title) + 2:
                token = token[: -len(title)]
                break
        if (
            token in STOPWORDS
            or _canon(token) in ALL_NUMBER_WORDS
            or _canon(token) in TITLES
            or len(token) < 2
        ):
            continue
        tokens.append(token)
    queries = list(tokens)
    if len(tokens) >= 2:
        queries.append(" ".join(tokens))
    return queries


def match_customer(
    text: str, customers: list[CustomerRecord]
) -> tuple[Optional[CustomerRecord], list[tuple[CustomerRecord, float]], Optional[str]]:
    """Return (confident match, ranked candidates, proposed new name)."""
    queries = _name_queries(text)
    if not queries or not customers:
        proposed = queries[0].title() if queries else None
        return None, [], proposed

    scored: list[tuple[CustomerRecord, float]] = []
    for customer in customers:
        best = 0.0
        for query in queries:
            for target in (customer.name, customer.name_hi or ""):
                if target:
                    best = max(best, name_score(query, target))
        scored.append((customer, round(best, 3)))
    scored.sort(key=lambda pair: pair[1], reverse=True)

    top = [pair for pair in scored if pair[1] >= 0.55][:3]
    if not top:
        return None, [], max(queries, key=len).title()

    best_customer, best_score = top[0]
    close_second = len(top) > 1 and top[1][1] >= 0.72 and (best_score - top[1][1]) < 0.25
    if best_score >= 0.84 and not close_second:
        return best_customer, top, None
    return None, top, None


# ---------------------------------------------------------------------------
# Clarifications and replies
# ---------------------------------------------------------------------------

def _money(value: int) -> str:
    return f"₹{value:,}"


def _is_payment_intent(intent: Optional[str]) -> bool:
    return intent in {"add_credit", "record_payment"}


def _reply_for_confirm(intent: str, customer_name: str, amount: int, lang: str) -> str:
    if lang == "hi":
        if intent == "add_credit":
            return f"Theek hai: {customer_name} ka {_money(amount)} udhar likh diya."
        return f"Theek hai: {customer_name} se {_money(amount)} jama likh diya."
    if intent == "add_credit":
        return f"Done: {_money(amount)} credit added for {customer_name}."
    return f"Done: {_money(amount)} payment recorded for {customer_name}."


def _repeat_clarification(lang: str, reason: str) -> dict:
    if lang == "hi":
        question = {
            "confidence": "Theek se sunai nahi diya. Dobara boliye.",
            "amount": "Kitna paisa? Amount dobara boliye.",
            "customer": "Kis customer ka? Naam dobara boliye.",
            "intent": "Udhar likhna hai ya payment? Bada button dabaiye.",
            "generic": "Samajh nahi aaya. Dobara boliye.",
        }[reason]
        repeat = "Dobara boliye"
    else:
        question = {
            "confidence": "I did not catch that clearly. Please say it again.",
            "amount": "How much? Please say the amount again.",
            "customer": "Which customer? Please say the name again.",
            "intent": "Is this a credit or a payment? Tap a big button.",
            "generic": "I did not understand. Please say it again.",
        }[reason]
        repeat = "Say again"

    options = [{"label": repeat, "kind": "repeat", "value": None, "customer_id": None}]
    if reason == "intent":
        if lang == "hi":
            options = [
                {"label": "Udhar", "kind": "intent", "value": "add_credit", "customer_id": None},
                {"label": "Payment", "kind": "intent", "value": "record_payment", "customer_id": None},
                {"label": repeat, "kind": "repeat", "value": None, "customer_id": None},
            ]
        else:
            options = [
                {"label": "Credit", "kind": "intent", "value": "add_credit", "customer_id": None},
                {"label": "Payment", "kind": "intent", "value": "record_payment", "customer_id": None},
                {"label": repeat, "kind": "repeat", "value": None, "customer_id": None},
            ]
    return {
        "type": "repeat",
        "question": question,
        "options": options,
    }


def _amount_clarification(values: list[int], lang: str) -> dict:
    options = [
        {"label": _money(v), "kind": "amount", "value": v, "customer_id": None}
        for v in values[:3]
    ]
    if lang == "hi":
        question = " ya ".join(_money(v) for v in values[:3]) + "? Bada button dabaiye."
    else:
        question = " or ".join(_money(v) for v in values[:3]) + "? Tap a big button."
    options.append({"label": "Dobara boliye" if lang == "hi" else "Say again",
                    "kind": "repeat", "value": None, "customer_id": None})
    return {"type": "amount", "question": question, "options": options}


def _customer_clarification(
    candidates: list[tuple[CustomerRecord, float]], lang: str
) -> dict:
    options = []
    for customer, _score in candidates:
        label = customer.name
        if customer.name_hi:
            label = f"{customer.name} / {customer.name_hi}"
        options.append({
            "label": label, "kind": "customer", "value": None,
            "customer_id": customer.id,
        })
    options.append({"label": "Dobara boliye" if lang == "hi" else "Say again",
                    "kind": "repeat", "value": None, "customer_id": None})
    question = "Kaun sa customer? Bada button dabaiye." if lang == "hi" else \
        "Which customer? Tap a big button."
    return {"type": "customer", "question": question, "options": options}


def _new_customer_clarification(name: str, lang: str) -> dict:
    if lang == "hi":
        question = f"Naya customer {name} add karein?"
        add_label = f"Haan, {name} add karein"
    else:
        question = f"Add {name} as a new customer?"
        add_label = f"Yes, add {name}"
    return {
        "type": "new_customer",
        "question": question,
        "options": [
            {"label": add_label, "kind": "create_customer", "value": name, "customer_id": None},
            {"label": "Dobara boliye" if lang == "hi" else "Say again",
             "kind": "repeat", "value": None, "customer_id": None},
        ],
    }


# ---------------------------------------------------------------------------
# Main parse
# ---------------------------------------------------------------------------

def parse_utterance(
    transcript: str,
    alternatives: Optional[list[dict]] = None,
    customers: Optional[list[CustomerRecord]] = None,
    confidence: Optional[float] = None,
    resolved_amount: Optional[int] = None,
    resolved_customer_id: Optional[int] = None,
    resolved_intent: Optional[str] = None,
) -> dict:
    """Parse one utterance into a safe, explainable decision."""
    customers = customers or []
    alternatives = alternatives or []
    alt_texts = [a.get("transcript", "") for a in alternatives if a.get("transcript")]
    alt_conf = [a.get("confidence") for a in alternatives if a.get("confidence") is not None]

    lang = detect_lang(transcript)
    intent = resolved_intent or detect_intent(transcript)
    main_amount, all_amounts = extract_amount(transcript)
    amount = resolved_amount if resolved_amount is not None else main_amount

    # Compare the main transcript plus up to two alternatives.
    alt_amount_sets: list[list[int]] = []
    for text in [transcript, *alt_texts[:2]]:
        _single, values = extract_amount(text)
        if values:
            alt_amount_sets.append(values)
    confident_alt_amounts = set()
    multi_amount = False
    for values in alt_amount_sets:
        if len(values) > 1:
            multi_amount = True
        for value in values:
            confident_alt_amounts.add(value)
    disagreement = len(confident_alt_amounts) > 1

    input_conf = confidence
    if input_conf is None:
        input_conf = alt_conf[0] if alt_conf else 1.0
    input_conf = max(0.0, min(1.0, float(input_conf)))

    # Resolve customer from the main transcript.
    matched, candidates, proposed = match_customer(transcript, customers)
    if resolved_customer_id is not None:
        for customer in customers:
            if customer.id == resolved_customer_id:
                matched = customer
                candidates = [(customer, 1.0)]
                proposed = None
                break

    # Aggregate confidence.
    parse_conf = 0.55
    if intent:
        parse_conf += 0.20
    if _is_payment_intent(intent):
        if amount is not None:
            parse_conf += 0.15
        if matched:
            parse_conf += 0.15
    else:
        parse_conf += 0.20
    if (resolved_amount is None and (disagreement or multi_amount)) or (
        candidates and not matched
    ):
        parse_conf = min(parse_conf, 0.60)
    final_conf = round(min(input_conf, parse_conf), 2)

    def customer_ref(customer: CustomerRecord, score: float = 1.0) -> dict:
        return {
            "id": customer.id,
            "name": customer.name,
            "name_hi": customer.name_hi,
            "score": score,
        }

    result = {
        "transcript": transcript,
        "intent": intent,
        "customer": customer_ref(matched, 1.0) if matched else None,
        "candidates": [customer_ref(c, s) for c, s in candidates],
        "proposed_customer": proposed,
        "amount": amount,
        "confidence": final_conf,
        "reply_lang": lang,
        "reply_text": "",
        "should_save": False,
        "needs_clarification": False,
        "clarification": None,
        "missing": [],
        "alternatives": list(dict.fromkeys([transcript, *alt_texts]))[:3],
        "data": None,
    }

    def ask(clarification: dict, reply: str, missing: Optional[list[str]] = None) -> dict:
        result["needs_clarification"] = True
        result["clarification"] = clarification
        result["reply_text"] = reply
        result["missing"] = missing or []
        result["should_save"] = False
        return result

    # ---- Intent required for credit/payment logic -------------------------
    if intent in {"add_credit", "record_payment"}:
        if resolved_amount is None and (disagreement or multi_amount):
            values = sorted(confident_alt_amounts) if confident_alt_amounts else all_amounts
            clarification = _amount_clarification(values, lang)
            return ask(clarification, clarification["question"], ["amount"])

        if amount is None:
            clarification = _repeat_clarification(lang, "amount")
            return ask(clarification, clarification["question"], ["amount"])

        if matched is None:
            if candidates:
                clarification = _customer_clarification(candidates, lang)
                return ask(clarification, clarification["question"], ["customer"])
            if proposed:
                clarification = _new_customer_clarification(proposed, lang)
                return ask(clarification, clarification["question"], ["customer"])
            clarification = _repeat_clarification(lang, "customer")
            return ask(clarification, clarification["question"], ["customer"])

        if final_conf < 0.7:
            clarification = _repeat_clarification(lang, "confidence")
            return ask(clarification, clarification["question"], ["confidence"])

        result["should_save"] = True
        result["reply_text"] = _reply_for_confirm(intent, matched.name, amount, lang)
        return result

    if intent == "balance_query":
        if matched is None:
            if candidates:
                clarification = _customer_clarification(candidates, lang)
                return ask(clarification, clarification["question"], ["customer"])
            if proposed:
                clarification = _new_customer_clarification(proposed, lang)
                return ask(clarification, clarification["question"], ["customer"])
            clarification = _repeat_clarification(lang, "customer")
            return ask(clarification, clarification["question"], ["customer"])
        result["reply_text"] = (
            f"{matched.name} ka balance nikal raha hoon."
            if lang == "hi" else f"Fetching {matched.name}'s balance."
        )
        return result

    if intent == "daily_summary":
        result["reply_text"] = (
            "Aaj ka hisaab dekh raha hoon." if lang == "hi"
            else "Fetching today's summary."
        )
        return result

    if intent == "send_reminder":
        if matched is None:
            if candidates:
                clarification = _customer_clarification(candidates, lang)
                return ask(clarification, clarification["question"], ["customer"])
            if proposed:
                clarification = _new_customer_clarification(proposed, lang)
                return ask(clarification, clarification["question"], ["customer"])
            clarification = _repeat_clarification(lang, "customer")
            return ask(clarification, clarification["question"], ["customer"])
        result["reply_text"] = (
            f"{matched.name} ke liye reminder taiyar karta hoon."
            if lang == "hi" else f"Preparing a reminder for {matched.name}."
        )
        return result

    if intent == "undo":
        result["reply_text"] = (
            "Kaunsi entry hatani hai? Neeche Undo dabaiye."
            if lang == "hi" else "Which entry should I remove? Tap Undo below."
        )
        return result

    # No intent: offer two big intent buttons instead of guessing.
    clarification = _repeat_clarification(lang, "intent")
    return ask(clarification, clarification["question"], ["intent"])
