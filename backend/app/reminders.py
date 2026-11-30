"""Polite reminder drafts. Never auto-send; never add facts beyond shop + amount."""
import re
from typing import Literal

from .parser import detect_lang

Tone = Literal["gentle", "firm", "festival"]
Lang = Literal["hi", "en"]


def _money(value: int) -> str:
    return f"₹{value:,}"


def build_message(
    shop_name: str,
    customer_name: str,
    balance: int,
    tone: Tone = "gentle",
    language: Lang = "hi",
) -> str:
    """Only customer name, shop name and amount appear in the message."""
    amount = _money(balance)
    if language == "hi":
        messages = {
            "gentle": (
                f"Namaste {customer_name} ji, {shop_name} ki taraf se yaad dila rahe hain: "
                f"aapka {amount} baaki hai. Dhanyavaad."
            ),
            "firm": (
                f"Namaste {customer_name} ji, {shop_name}: aapka {amount} baaki hai. "
                f"Kripya jaldi bhugtan karein. Dhanyavaad."
            ),
            "festival": (
                f"Namaste {customer_name} ji, {shop_name} ki taraf se shubhkamnayein. "
                f"Aapka {amount} baaki hai. Dhanyavaad."
            ),
        }
    else:
        messages = {
            "gentle": (
                f"Namaste {customer_name} ji, a gentle reminder from {shop_name}: "
                f"{amount} is pending. Thank you."
            ),
            "firm": (
                f"Namaste {customer_name} ji, {shop_name}: {amount} is still pending. "
                f"Please settle it soon. Thank you."
            ),
            "festival": (
                f"Namaste {customer_name} ji, festive greetings from {shop_name}. "
                f"{amount} is pending. Thank you."
            ),
        }
    return messages[tone]


def wa_link(phone: str | None, message: str) -> str:
    """Return a click-to-chat link. The shopkeeper still taps Send in WhatsApp."""
    from urllib.parse import quote

    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        digits = "91" + digits  # default to India for 10-digit demo numbers
    target = f"https://wa.me/{digits}" if digits else "https://wa.me/"
    return f"{target}?text={quote(message)}"


def resolve_language(requested: str, customer_language: str) -> Lang:
    if requested in ("hi", "en"):
        return requested  # type: ignore[return-value]
    if customer_language in ("hi", "en"):
        return customer_language  # type: ignore[return-value]
    return detect_lang(customer_language)  # type: ignore[return-value]
