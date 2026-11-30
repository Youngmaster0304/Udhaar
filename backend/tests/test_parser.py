"""Parser tests: 40 utterances, number words, fuzzy names, safety rules."""
import pytest

from app.parser import CustomerRecord, extract_amount, parse_utterance

CUSTOMERS = [
    CustomerRecord(1, "Sharma", "शर्मा"),
    CustomerRecord(2, "Ramesh", "रमेश"),
    CustomerRecord(3, "Sunita", "सुनीता"),
    CustomerRecord(4, "Imran", "इमरान"),
    CustomerRecord(5, "Lakshmi", "लक्ष्मी"),
]

CASES = [
    # id, transcript, intent, customer, amount, should_save, clarification
    ("noisy-450", "Sharma ji char so pachas udhar", "add_credit", "Sharma", 450, True, None),
    ("noisy-sarma", "Sarma ji char so pachas udhar", "add_credit", "Sharma", 450, True, None),
    ("devanagari", "शर्मा जी चार सौ पचास उधार", "add_credit", "Sharma", 450, True, None),
    ("dedh-sau", "Ramesh ko dedh sau udhar", "add_credit", "Ramesh", 150, True, None),
    ("dhai-sau", "Ramesh ko dhai sau udhar", "add_credit", "Ramesh", 250, True, None),
    ("saade-teen", "Ramesh ko saade teen sau udhar", "add_credit", "Ramesh", 350, True, None),
    ("four-fifty", "Sunita ko four fifty udhar", "add_credit", "Sunita", 450, True, None),
    ("digits", "Imran ko 500 udhar", "add_credit", "Imran", 500, True, None),
    ("dev-digits", "Imran ko १५० उधार", "add_credit", "Imran", 150, True, None),
    ("2k", "Lakshmi ko 2 hazaar udhar", "add_credit", "Lakshmi", 2000, True, None),
    ("comma", "Sharma ko 1,200 udhar", "add_credit", "Sharma", 1200, True, None),
    ("hundreds-plus", "Ramesh ko panch sau bees udhar", "add_credit", "Ramesh", 520, True, None),
    ("dedh-hazar", "Sunita ko dedh hazar udhar", "add_credit", "Sunita", 1500, True, None),
    ("payment-paid", "Imran ko 250 paid", "record_payment", "Imran", 250, True, None),
    ("payment-jama", "Imran ne do sau jama kiya", "record_payment", "Imran", 200, True, None),
    ("payment-diya", "Lakshmi ne 300 diya", "record_payment", "Lakshmi", 300, True, None),
    ("credit-udhar-diya", "Sharma ko 500 udhar diya", "add_credit", "Sharma", 500, True, None),
    ("balance-1", "Sharma ka balance kitna hai", "balance_query", "Sharma", None, False, None),
    ("balance-2", "Ramesh kitna baaki hai", "balance_query", "Ramesh", None, False, None),
    ("balance-3", "kitna udhar hai Sharma ka", "balance_query", "Sharma", None, False, None),
    ("summary-1", "aaj ka hisab batao", "daily_summary", None, None, False, None),
    ("summary-2", "aaj kitna udhar hua", "daily_summary", None, None, False, None),
    ("reminder-1", "Sharma ko reminder bhej do", "send_reminder", "Sharma", None, False, None),
    ("reminder-2", "Ramesh ko yaad dila do", "send_reminder", "Ramesh", None, False, None),
    ("undo-1", "undo karo", "undo", None, None, False, None),
    ("undo-2", "galat entry hatao", "undo", None, None, False, None),
    ("do-sau", "Sharma ko do sau udhar", "add_credit", "Sharma", 200, True, None),
    ("no-intent", "Sharma ko 200", None, "Sharma", 200, False, "repeat"),
    ("no-name", "200 udhar", "add_credit", None, 200, False, "repeat"),
    ("no-amount", "Sharma ji udhar", "add_credit", "Sharma", None, False, "repeat"),
    ("low-confidence", "Sharma ji 450 udhar", "add_credit", "Sharma", 450, False, "repeat"),
    ("two-amounts", "Sharma ji 450 aur 500 udhar", "add_credit", "Sharma", None, False, "amount"),
    ("alt-disagree", "Sharma ji char so udhar", "add_credit", "Sharma", 400, False, "amount"),
    ("alt-agree", "Ramesh ko 450 udhar", "add_credit", "Ramesh", 450, True, None),
    ("mixed-script", "शर्मा ji 450 udhar", "add_credit", "Sharma", 450, True, None),
    ("sharmaji", "Sharmaji ko 200 udhar", "add_credit", "Sharma", 200, True, None),
    ("pachas", "Ramesh ko pachas udhar", "add_credit", "Ramesh", 50, True, None),
    ("sava", "Lakshmi ko sava do sau udhar", "add_credit", "Lakshmi", 225, True, None),
    ("twelve-sau", "Imran ko 12 sau udhar", "add_credit", "Imran", 1200, True, None),
    ("english", "Add 450 credit for Sharma", "add_credit", "Sharma", 450, True, None),
]

def run(text: str, **kwargs):
    return parse_utterance(text, customers=CUSTOMERS, **kwargs)


def test_case_count_is_40():
    assert len(CASES) == 40


@pytest.mark.parametrize(
    "case_id,text,intent,customer,amount,should_save,clarification",
    CASES,
    ids=[row[0] for row in CASES],
)
def test_utterance(case_id, text, intent, customer, amount, should_save, clarification):
    kwargs = {}
    if case_id == "alt-disagree":
        kwargs["alternatives"] = [
            {"transcript": "Sharma ji char so pachas udhar", "confidence": 0.9}
        ]
    if case_id == "alt-agree":
        kwargs["alternatives"] = [{"transcript": text, "confidence": 0.95}]
    if case_id == "low-confidence":
        kwargs["confidence"] = 0.55
    result = run(text, **kwargs)

    assert result["intent"] == intent
    assert (result["customer"]["name"] if result["customer"] else None) == customer
    assert result["amount"] == amount
    assert result["should_save"] is should_save
    clar = result["clarification"]["type"] if result["clarification"] else None
    assert clar == clarification
    assert result["reply_text"]
    if should_save:
        assert result["confidence"] >= 0.7
        assert result["missing"] == []


@pytest.mark.parametrize(
    "text,expected",
    [
        ("sau", 100),
        ("dedh sau", 150),
        ("dhai sau", 250),
        ("saade teen sau", 350),
        ("char so pachas", 450),
        ("four fifty", 450),
        ("चार सौ पचास", 450),
        ("१५०", 150),
        ("2 hazaar", 2000),
        ("dedh hazar", 1500),
        ("panch sau bees", 520),
        ("sava do sau", 225),
        ("12 sau", 1200),
        ("1,200", 1200),
        ("pachas", 50),
    ],
)
def test_numbers(text, expected):
    single, _all = extract_amount(text)
    assert single == expected


def test_bare_do_is_not_an_amount():
    single, values = extract_amount("reminder bhej do")
    assert single is None
    assert values == []


def test_fuzzy_names_sharma_sarma_devanagari():
    assert run("Sarma ji 300 udhar")["customer"]["name"] == "Sharma"
    assert run("शर्मा जी ३०० उधार")["customer"]["name"] == "Sharma"
    assert run("Sharmaji ko 200 udhar")["customer"]["name"] == "Sharma"


def test_no_match_proposes_new_customer():
    result = run("Gopal ko 200 udhar")
    assert result["customer"] is None
    assert result["proposed_customer"] == "Gopal"
    assert result["clarification"]["type"] == "new_customer"
    assert result["should_save"] is False


def test_ambiguous_name_returns_candidates():
    close = [
        CustomerRecord(1, "Sharma", "शर्मा"),
        CustomerRecord(9, "Sharmila", "शर्मिला"),
    ]
    result = parse_utterance("Sharma ko 450 udhar", customers=close)
    assert result["customer"] is None
    assert result["clarification"]["type"] == "customer"
    assert len(result["candidates"]) >= 2
    assert result["should_save"] is False


def test_resolved_amount_skips_alternative_disagreement():
    result = run(
        "Sharma ji char so udhar",
        alternatives=[{"transcript": "Sharma ji char so pachas udhar", "confidence": 0.9}],
        resolved_amount=450,
    )
    assert result["amount"] == 450
    assert result["should_save"] is True


def test_reply_language_follows_speaker():
    assert run("Sharma ko 200 udhar")["reply_lang"] == "hi"
    assert run("Add 200 credit for Sharma")["reply_lang"] == "en"


def test_low_confidence_never_saves():
    result = run("Sharma ko 200 udhar", confidence=0.4)
    assert result["should_save"] is False
    assert result["clarification"]["type"] == "repeat"


def test_missing_customer_and_amount_never_save():
    assert run("200 udhar")["should_save"] is False
    assert run("Sharma ji udhar")["should_save"] is False
