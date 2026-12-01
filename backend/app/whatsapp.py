"""Automatic WhatsApp payment reminders.

Safe defaults:
- ``mock`` records what would be sent; no real message leaves the machine.
- ``cloud`` uses Meta's WhatsApp Business Cloud API and requires an approved
  template, access token, and phone-number id.
- One message per customer per month, even if the scheduler runs repeatedly.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from .config import (
    WHATSAPP_ACCESS_TOKEN,
    WHATSAPP_API_VERSION,
    WHATSAPP_AUTO_SEND,
    WHATSAPP_MODE,
    WHATSAPP_PHONE_NUMBER_ID,
    WHATSAPP_REMINDER_DAYS,
    WHATSAPP_REQUIRE_CONSENT,
    WHATSAPP_SEND_HOUR_IST,
    WHATSAPP_TEMPLATE_LANG_EN,
    WHATSAPP_TEMPLATE_LANG_HI,
    WHATSAPP_TEMPLATE_NAME,
)
from .ledger import customer_balance, shop_customers
from .models import Customer, Entry, ReminderLog, Shop, utcnow

logger = logging.getLogger("udhaar.whatsapp")
IST = timedelta(hours=5, minutes=30)


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def period_key(now: Optional[datetime] = None) -> str:
    """Month key in IST, used to send at most once per customer per month."""
    return ((now or _now()) + IST).strftime("%Y-%m")


def normalize_phone(phone: Optional[str]) -> Optional[str]:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    elif len(digits) == 11 and digits.startswith("0"):
        digits = "91" + digits[1:]
    if 11 <= len(digits) <= 15 and digits.startswith("91"):
        return digits
    return None


def oldest_credit_at(db: Session, customer_id: int) -> Optional[datetime]:
    return (
        db.query(func.min(Entry.created_at))
        .filter(
            Entry.customer_id == customer_id,
            Entry.kind == "credit",
            Entry.status == "active",
        )
        .scalar()
    )


def due_customers(
    db: Session,
    shop_id: int,
    *,
    days: Optional[int] = None,
    now: Optional[datetime] = None,
    period: Optional[str] = None,
    require_consent: Optional[bool] = None,
) -> list[dict]:
    """Customers whose oldest unpaid credit is at least ``days`` old."""
    now = now or _now()
    days = WHATSAPP_REMINDER_DAYS if days is None else days
    period = period or period_key(now)
    require_consent = WHATSAPP_REQUIRE_CONSENT if require_consent is None else require_consent
    cutoff = now - timedelta(days=days)
    rows: list[dict] = []
    for customer in shop_customers(db, shop_id):
        balance = customer_balance(db, customer.id)
        oldest = oldest_credit_at(db, customer.id)
        if balance <= 0 or oldest is None or oldest > cutoff:
            continue
        phone = normalize_phone(customer.phone)
        already = (
            db.query(ReminderLog)
            .filter(
                ReminderLog.customer_id == customer.id,
                ReminderLog.period == period,
                ReminderLog.status == "sent",
            )
            .first()
        )
        consented = bool(customer.whatsapp_opt_in)
        sendable = bool(phone) and (consented or not require_consent) and already is None
        rows.append(
            {
                "customer_id": customer.id,
                "name": customer.name,
                "name_hi": customer.name_hi,
                "phone": phone,
                "language": customer.language,
                "balance": balance,
                "oldest_credit_at": oldest.isoformat(),
                "days_pending": max(0, (now - oldest).days),
                "opted_in": consented,
                "already_sent": already is not None,
                "sendable": sendable,
            }
        )
    rows.sort(key=lambda row: row["balance"], reverse=True)
    return rows


def _template_language(customer: Customer) -> str:
    return WHATSAPP_TEMPLATE_LANG_EN if customer.language == "en" else WHATSAPP_TEMPLATE_LANG_HI


def _template_payload(customer: Customer, balance: int, shop: Shop) -> dict:
    return {
        "messaging_product": "whatsapp",
        "to": normalize_phone(customer.phone),
        "type": "template",
        "template": {
            "name": WHATSAPP_TEMPLATE_NAME,
            "language": {"code": _template_language(customer)},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": customer.name},
                        {"type": "text", "text": f"₹{balance:,}"},
                        {"type": "text", "text": shop.name},
                    ],
                }
            ],
        },
    }


async def _send_cloud(customer: Customer, balance: int, shop: Shop) -> tuple[str, Optional[str]]:
    if not WHATSAPP_ACCESS_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        raise RuntimeError("WhatsApp Cloud API credentials are not configured")
    url = (
        f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/"
        f"{WHATSAPP_PHONE_NUMBER_ID}/messages"
    )
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            url,
            json=_template_payload(customer, balance, shop),
            headers={
                "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
                "Content-Type": "application/json",
            },
        )
    if response.status_code >= 400:
        message = "WhatsApp rejected the reminder"
        try:
            message = response.json().get("error", {}).get("message", message)
        except ValueError:
            pass
        raise RuntimeError(message)
    try:
        message_id = response.json().get("messages", [{}])[0].get("id")
    except (ValueError, IndexError, TypeError):
        message_id = None
    return "sent", message_id


def _upsert_log(
    db: Session,
    *,
    customer: Customer,
    shop: Shop,
    period: str,
    balance: int,
    status: str,
    provider: str,
    provider_message_id: Optional[str] = None,
    error: Optional[str] = None,
) -> ReminderLog:
    log = (
        db.query(ReminderLog)
        .filter(ReminderLog.customer_id == customer.id, ReminderLog.period == period)
        .first()
    )
    if log is None:
        log = ReminderLog(
            shop_id=shop.id,
            customer_id=customer.id,
            period=period,
            phone=normalize_phone(customer.phone),
            balance=balance,
            status=status,
            provider=provider,
        )
        db.add(log)
    log.balance = balance
    log.status = status
    log.provider = provider
    log.provider_message_id = provider_message_id
    log.error = error
    log.sent_at = _now() if status == "sent" else None
    db.commit()
    db.refresh(log)
    return log


async def send_reminder(
    db: Session,
    *,
    customer: Customer,
    shop: Shop,
    balance: int,
    period: str,
) -> dict:
    existing = (
        db.query(ReminderLog)
        .filter(
            ReminderLog.customer_id == customer.id,
            ReminderLog.period == period,
            ReminderLog.status == "sent",
        )
        .first()
    )
    if existing is not None:
        return {"status": "skipped", "reason": "already_sent", "customer_id": customer.id}

    phone = normalize_phone(customer.phone)
    if not phone:
        return {"status": "skipped", "reason": "missing_phone", "customer_id": customer.id}
    if WHATSAPP_REQUIRE_CONSENT and not customer.whatsapp_opt_in:
        return {"status": "skipped", "reason": "no_consent", "customer_id": customer.id}

    mode = WHATSAPP_MODE.lower()
    if mode == "off":
        return {"status": "skipped", "reason": "disabled", "customer_id": customer.id}
    if mode == "mock":
        log = _upsert_log(
            db,
            customer=customer,
            shop=shop,
            period=period,
            balance=balance,
            status="sent",
            provider="mock",
            provider_message_id=f"mock-{uuid4().hex[:12]}",
        )
        return {
            "status": "sent",
            "mode": "mock",
            "customer_id": customer.id,
            "name": customer.name,
            "message_id": log.provider_message_id,
        }
    if mode != "cloud":
        return {"status": "skipped", "reason": "unknown_mode", "customer_id": customer.id}

    try:
        status, message_id = await _send_cloud(customer, balance, shop)
    except (RuntimeError, httpx.HTTPError) as exc:
        _upsert_log(
            db,
            customer=customer,
            shop=shop,
            period=period,
            balance=balance,
            status="failed",
            provider="cloud",
            error=str(exc)[:500],
        )
        logger.warning("WhatsApp reminder failed for customer_id=%s", customer.id)
        return {
            "status": "failed",
            "mode": "cloud",
            "customer_id": customer.id,
            "error": str(exc),
        }
    log = _upsert_log(
        db,
        customer=customer,
        shop=shop,
        period=period,
        balance=balance,
        status=status,
        provider="cloud",
        provider_message_id=message_id,
    )
    return {
        "status": status,
        "mode": "cloud",
        "customer_id": customer.id,
        "name": customer.name,
        "message_id": log.provider_message_id,
    }


async def run_auto_reminders(
    db: Session,
    shop: Shop,
    *,
    confirm: bool = False,
    now: Optional[datetime] = None,
) -> dict:
    """Preview by default. With ``confirm=True`` sends eligible reminders."""
    period = period_key(now)
    due = due_customers(db, shop.id, now=now, period=period)
    if not confirm:
        return {
            "ok": True,
            "sent": 0,
            "preview": True,
            "period": period,
            "due_count": len(due),
            "sendable_count": sum(1 for row in due if row["sendable"]),
            "customers": due,
        }

    results = []
    for row in due:
        if not row["sendable"]:
            reason = (
                "already_sent"
                if row["already_sent"]
                else "no_consent"
                if not row["opted_in"] and WHATSAPP_REQUIRE_CONSENT
                else "missing_phone"
            )
            results.append(
                {"status": "skipped", "reason": reason, "customer_id": row["customer_id"]}
            )
            continue
        customer = db.query(Customer).filter(Customer.id == row["customer_id"]).first()
        if customer is None:
            continue
        results.append(
            await send_reminder(
                db,
                customer=customer,
                shop=shop,
                balance=customer_balance(db, customer.id),
                period=period,
            )
        )
    return {
        "ok": True,
        "preview": False,
        "period": period,
        "due_count": len(due),
        "attempted": len(results),
        "sent": sum(1 for row in results if row["status"] == "sent"),
        "failed": sum(1 for row in results if row["status"] == "failed"),
        "skipped": sum(1 for row in results if row["status"] == "skipped"),
        "results": results,
    }


def auto_status(db: Session, shop: Shop) -> dict:
    period = period_key()
    due = due_customers(db, shop.id, period=period)
    last = (
        db.query(func.max(ReminderLog.created_at))
        .filter(ReminderLog.shop_id == shop.id)
        .scalar()
    )
    return {
        "mode": WHATSAPP_MODE,
        "auto_send": bool(WHATSAPP_AUTO_SEND),
        "require_consent": bool(WHATSAPP_REQUIRE_CONSENT),
        "days": WHATSAPP_REMINDER_DAYS,
        "send_hour_ist": WHATSAPP_SEND_HOUR_IST,
        "template": WHATSAPP_TEMPLATE_NAME,
        "period": period,
        "due_count": len(due),
        "sendable_count": sum(1 for row in due if row["sendable"]),
        "customers": due,
        "last_run": last.isoformat() if last else None,
    }


def seconds_until_next_send(now: Optional[datetime] = None) -> float:
    now_ist = (now or _now()) + IST
    target = now_ist.replace(
        hour=max(0, min(23, WHATSAPP_SEND_HOUR_IST)),
        minute=0,
        second=0,
        microsecond=0,
    )
    if target <= now_ist:
        target += timedelta(days=1)
    return max(1.0, (target - now_ist).total_seconds())
