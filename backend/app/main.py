"""FastAPI app for the Bolti Bahi / udhaar voice ledger."""
from __future__ import annotations

import base64
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .config import FRONTEND_ORIGINS, STT_PROVIDER
from .db import get_db, init_db
from .ledger import (
    customer_balance,
    customer_totals,
    entry_out,
    shop_customers,
    today_bounds_utc,
)
from .models import Customer, Entry, Shop, UtteranceLog
from .parser import CustomerRecord, detect_lang, parse_utterance
from .reminders import build_message, resolve_language, wa_link
from .schemas import (
    BalanceOut,
    CustomerCreate,
    CustomerOut,
    EntryCreate,
    EntryOut,
    ParseRequest,
    ParseResponse,
    ReminderOut,
    ReminderRequest,
    SummaryOut,
)
from .stt import STTError, get_stt_adapter


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Bolti Bahi API",
    description="Voice-first udhaar ledger. Never saves low-confidence or ambiguous entries.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


class STTRequest(BaseModel):
    audio_base64: Optional[str] = None
    hint: Optional[str] = Field(default=None, max_length=500)
    language: str = "auto"


def _shop(db: Session) -> Shop:
    shop = db.query(Shop).first()
    if shop is None:  # safety net when seeding is disabled
        shop = Shop(name="Demo Shop", name_hi="डेमो दुकान", language="hi")
        db.add(shop)
        db.commit()
        db.refresh(shop)
    return shop


def _customer_or_404(db: Session, customer_id: int, shop_id: int) -> Customer:
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.shop_id == shop_id)
        .first()
    )
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


def _today_summary(db: Session, shop_id: int) -> SummaryOut:
    start, end = today_bounds_utc()
    entries = (
        db.query(Entry)
        .filter(
            Entry.shop_id == shop_id,
            Entry.status == "active",
            Entry.created_at >= start,
            Entry.created_at < end,
        )
        .order_by(Entry.created_at.desc(), Entry.id.desc())
        .all()
    )
    credit_total = sum(e.amount for e in entries if e.kind == "credit")
    payment_total = sum(e.amount for e in entries if e.kind == "payment")
    return SummaryOut(
        date=(start + timedelta(hours=5, minutes=30)).date().isoformat(),
        credit_total=credit_total,
        payment_total=payment_total,
        net_change=credit_total - payment_total,
        entry_count=len(entries),
        entries=[entry_out(e, customer_balance(db, e.customer_id, e.id)) for e in entries],
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "stt_provider": STT_PROVIDER, "time_utc": datetime.now(timezone.utc).isoformat()}


@app.get("/shop")
def shop_info(db: Session = Depends(get_db)) -> dict:
    shop = _shop(db)
    return {"id": shop.id, "name": shop.name, "name_hi": shop.name_hi, "language": shop.language}


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

@app.post("/parse", response_model=ParseResponse)
def parse(body: ParseRequest, db: Session = Depends(get_db)) -> ParseResponse:
    shop = _shop(db)
    customers = [
        CustomerRecord(id=c.id, name=c.name, name_hi=c.name_hi)
        for c in shop_customers(db, shop.id)
    ]
    parsed = parse_utterance(
        transcript=body.transcript,
        alternatives=[a.model_dump() for a in body.alternatives],
        customers=customers,
        confidence=body.confidence,
        resolved_amount=body.resolved_amount,
        resolved_customer_id=body.resolved_customer_id,
        resolved_intent=body.resolved_intent,
    )

    intent = parsed.get("intent")
    customer = parsed.get("customer")
    lang = parsed["reply_lang"]

    if intent == "balance_query" and customer:
        balance = customer_balance(db, customer["id"])
        parsed["data"] = {"customer_id": customer["id"], "balance": balance}
        parsed["reply_text"] = (
            f"{customer['name']} ka ₹{balance:,} baaki hai."
            if lang == "hi"
            else f"{customer['name']}'s balance is ₹{balance:,}."
        )

    if intent == "daily_summary":
        summary = _today_summary(db, shop.id)
        parsed["data"] = summary.model_dump(mode="json")
        parsed["reply_text"] = (
            f"Aaj ₹{summary.credit_total:,} udhar, ₹{summary.payment_total:,} jama. "
            f"Net ₹{summary.net_change:,}."
            if lang == "hi"
            else f"Today: ₹{summary.credit_total:,} credit, ₹{summary.payment_total:,} payment. "
            f"Net ₹{summary.net_change:,}."
        )

    if intent == "send_reminder" and customer:
        balance = customer_balance(db, customer["id"])
        parsed["data"] = {
            "customer_id": customer["id"],
            "balance": balance,
            "language": lang,
        }
        if balance <= 0:
            parsed["reply_text"] = (
                f"{customer['name']} ka koi baaki nahi hai."
                if lang == "hi" else f"{customer['name']} has no pending balance."
            )

    if intent == "undo":
        latest = (
            db.query(Entry)
            .filter(Entry.shop_id == shop.id, Entry.status == "active")
            .order_by(Entry.created_at.desc(), Entry.id.desc())
            .first()
        )
        parsed["data"] = {"entry_id": latest.id if latest else None}

    return ParseResponse(**parsed)


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------

@app.post("/entries", response_model=EntryOut, status_code=201)
def create_entry(body: EntryCreate, db: Session = Depends(get_db)) -> EntryOut:
    shop = _shop(db)
    customer = _customer_or_404(db, body.customer_id, shop.id)

    # Server-side safety rule: low-confidence voice entries are never stored.
    if body.confidence < 0.7:
        raise HTTPException(
            status_code=422,
            detail="Confidence below 0.70. Ask the shopkeeper to repeat; do not save.",
        )
    if body.amount <= 0:
        raise HTTPException(status_code=422, detail="Amount must be greater than zero")

    entry = Entry(
        shop_id=shop.id,
        customer_id=customer.id,
        kind="credit" if body.intent == "add_credit" else "payment",
        amount=body.amount,
        status="active",
        source=body.source,
        transcript=body.transcript or None,
        confidence=body.confidence,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    db.add(
        UtteranceLog(
            shop_id=shop.id,
            transcript=body.transcript,
            alternatives=json.dumps(body.alternatives),
            confidence=body.confidence,
            was_corrected=body.was_corrected,
            intent=body.intent,
            customer_id=customer.id,
            amount=body.amount,
            saved=True,
        )
    )
    db.commit()
    db.refresh(entry)
    return entry_out(entry, customer_balance(db, customer.id))


@app.post("/entries/{entry_id}/undo", response_model=EntryOut)
def undo_entry(entry_id: int, db: Session = Depends(get_db)) -> EntryOut:
    shop = _shop(db)
    entry = (
        db.query(Entry)
        .filter(Entry.id == entry_id, Entry.shop_id == shop.id)
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    if entry.status == "undone":
        raise HTTPException(status_code=409, detail="Entry is already undone")

    entry.status = "undone"
    entry.undone_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(
        UtteranceLog(
            shop_id=shop.id,
            transcript=entry.transcript or f"undo entry {entry.id}",
            alternatives=json.dumps([]),
            confidence=entry.confidence,
            was_corrected=True,
            intent="undo",
            customer_id=entry.customer_id,
            amount=entry.amount,
            saved=False,
        )
    )
    db.commit()
    db.refresh(entry)
    return entry_out(entry, customer_balance(db, entry.customer_id))


# ---------------------------------------------------------------------------
# Customers and balances
# ---------------------------------------------------------------------------

@app.get("/customers", response_model=list[CustomerOut])
def list_customers(db: Session = Depends(get_db)) -> list[CustomerOut]:
    shop = _shop(db)
    return [
        CustomerOut(
            id=c.id,
            name=c.name,
            name_hi=c.name_hi,
            phone=c.phone,
            language=c.language,
            balance=customer_balance(db, c.id),
        )
        for c in shop_customers(db, shop.id)
    ]


@app.post("/customers", response_model=CustomerOut, status_code=201)
def create_customer(body: CustomerCreate, db: Session = Depends(get_db)) -> CustomerOut:
    shop = _shop(db)
    existing = (
        db.query(Customer)
        .filter(Customer.shop_id == shop.id, Customer.name.ilike(body.name))
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Customer name already exists")
    customer = Customer(
        shop_id=shop.id,
        name=body.name,
        name_hi=body.name_hi,
        phone=body.phone,
        language=body.language,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return CustomerOut(
        id=customer.id,
        name=customer.name,
        name_hi=customer.name_hi,
        phone=customer.phone,
        language=customer.language,
        balance=0,
    )


@app.get("/customers/{customer_id}/balance", response_model=BalanceOut)
def get_balance(customer_id: int, db: Session = Depends(get_db)) -> BalanceOut:
    shop = _shop(db)
    customer = _customer_or_404(db, customer_id, shop.id)
    credit, payment = customer_totals(db, customer_id)
    return BalanceOut(
        customer_id=customer.id,
        customer_name=customer.name,
        balance=credit - payment,
        credit_total=credit,
        payment_total=payment,
    )


@app.get("/customers/{customer_id}/entries", response_model=list[EntryOut])
def customer_entries(
    customer_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[EntryOut]:
    shop = _shop(db)
    _customer_or_404(db, customer_id, shop.id)
    entries = (
        db.query(Entry)
        .filter(
            Entry.customer_id == customer_id,
            Entry.shop_id == shop.id,
            Entry.status == "active",
        )
        .order_by(Entry.created_at.desc(), Entry.id.desc())
        .limit(limit)
        .all()
    )
    return [entry_out(e, customer_balance(db, customer_id, e.id)) for e in entries]


# ---------------------------------------------------------------------------
# Summary, reminders, STT
# ---------------------------------------------------------------------------

@app.get("/summary/today", response_model=SummaryOut)
def summary_today(db: Session = Depends(get_db)) -> SummaryOut:
    return _today_summary(db, _shop(db).id)


@app.post("/reminders/draft", response_model=ReminderOut)
def reminder_draft(body: ReminderRequest, db: Session = Depends(get_db)) -> ReminderOut:
    shop = _shop(db)
    customer = _customer_or_404(db, body.customer_id, shop.id)
    balance = customer_balance(db, customer.id)
    if balance <= 0:
        raise HTTPException(status_code=400, detail="No pending balance for this customer")

    language = resolve_language(body.language, customer.language)
    message = build_message(shop.name, customer.name, balance, body.tone, language)
    return ReminderOut(
        customer_id=customer.id,
        customer_name=customer.name,
        balance=balance,
        tone=body.tone,
        language=language,
        message=message,
        wa_link=wa_link(customer.phone, message),
        auto_send=False,
    )


@app.post("/stt/transcribe")
async def transcribe(body: STTRequest) -> dict:
    """Optional audio endpoint. Browser mode posts a transcript to /parse instead."""
    try:
        adapter = get_stt_adapter()
        audio = b""
        if body.audio_base64:
            try:
                audio = base64.b64decode(body.audio_base64)
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(status_code=422, detail="audio_base64 is invalid") from exc
        result = await adapter.transcribe(audio, body.language, body.hint)
        return result.as_dict()
    except STTError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Privacy: shopkeeper deletes their data
# ---------------------------------------------------------------------------

@app.delete("/shop/data")
def delete_shop_data(
    confirm: bool = Query(default=False, description="Must be true to delete"),
    db: Session = Depends(get_db),
) -> dict:
    if not confirm:
        raise HTTPException(status_code=400, detail="Pass ?confirm=true to delete data")
    shop = _shop(db)
    entries = db.query(Entry).filter(Entry.shop_id == shop.id).delete(synchronize_session=False)
    logs = (
        db.query(UtteranceLog)
        .filter(UtteranceLog.shop_id == shop.id)
        .delete(synchronize_session=False)
    )
    customers = (
        db.query(Customer)
        .filter(Customer.shop_id == shop.id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {
        "deleted": {"entries": entries, "utterance_logs": logs, "customers": customers},
        "shop_kept": True,
    }
