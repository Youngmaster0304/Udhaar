"""Reminder wording is polite, limited to shop + amount, and never auto-sent."""
from app.reminders import build_message, resolve_language, wa_link


def test_three_tones_both_languages():
    for tone in ("gentle", "firm", "festival"):
        for language in ("hi", "en"):
            message = build_message("Chai Corner", "Sharma", 450, tone, language)
            assert "₹450" in message
            assert "Chai Corner" in message
            assert "Sharma" in message
            assert len(message) < 220


def test_message_has_no_shaming_or_extra_details():
    for tone in ("gentle", "firm", "festival"):
        message = build_message("Chai Corner", "Sharma", 120, tone, "hi").lower()
        for extra in ("defaulter", "sharam", "last warning", "police", "date", "address"):
            assert extra not in message


def test_wa_link_with_and_without_phone():
    link = wa_link("9000000001", "Namaste ₹100 baaki")
    assert link.startswith("https://wa.me/919000000001?text=")
    assert "%20" in link  # spaces are URL encoded
    generic = wa_link(None, "Namaste")
    assert generic.startswith("https://wa.me/?text=")


def test_language_resolution():
    assert resolve_language("auto", "hi") == "hi"
    assert resolve_language("auto", "en") == "en"
    assert resolve_language("en", "hi") == "en"
    assert resolve_language("hi", "en") == "hi"
