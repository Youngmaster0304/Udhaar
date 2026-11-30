"""Small ledger helpers: balances, today's window, entry serialisation."""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .models import Customer, Entry
from .schemas import EntryOut

# India Standard Time is a fixed offset, so no external tz database is needed.
IST = timedelta(hours=5, minutes=30)


def customer_balance(db: Session, customer_id: int, upto_entry_id: int | None = None) -> int:
    query = db.query(Entry).filter(
        Entry.customer_id == customer_id, Entry.status == "active"
    )
    if upto_entry_id is not None:
        query = query.filter(Entry.id <= upto_entry_id)
    credit = sum(e.amount for e in query if e.kind == "credit")
    payment = sum(e.amount for e in query if e.kind == "payment")
    return credit - payment


def customer_totals(db: Session, customer_id: int) -> tuple[int, int]:
    entries = (
        db.query(Entry)
        .filter(Entry.customer_id == customer_id, Entry.status == "active")
        .all()
    )
    credit = sum(e.amount for e in entries if e.kind == "credit")
    payment = sum(e.amount for e in entries if e.kind == "payment")
    return credit, payment


def today_bounds_utc() -> tuple[datetime, datetime]:
    now_ist = datetime.utcnow() + IST
    start_ist = now_ist.replace(hour=0, minute=0, second=0, microsecond=0)
    start_utc = start_ist - IST
    return start_utc, start_utc + timedelta(days=1)


def entry_out(entry: Entry, balance_after: int) -> EntryOut:
    return EntryOut(
        id=entry.id,
        customer_id=entry.customer_id,
        customer_name=entry.customer.name if entry.customer else "",
        type=entry.kind,
        amount=entry.amount,
        status=entry.status,
        source=entry.source,
        confidence=entry.confidence,
        transcript=entry.transcript,
        created_at=entry.created_at,
        undone_at=entry.undone_at,
        balance_after=balance_after,
    )


def shop_customers(db: Session, shop_id: int) -> list[Customer]:
    return (
        db.query(Customer)
        .filter(Customer.shop_id == shop_id)
        .order_by(Customer.name.asc())
        .all()
    )
