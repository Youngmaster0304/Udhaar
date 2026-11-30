"""SQLAlchemy tables: shops, customers, entries, utterance_logs."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .db import Base


def utcnow() -> datetime:
    # Naive UTC keeps SQLite comparisons simple and portable to Postgres.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Shop(Base):
    __tablename__ = "shops"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    name_hi = Column(String(120), nullable=True)
    language = Column(String(8), nullable=False, default="hi")
    created_at = Column(DateTime, default=utcnow, nullable=False)

    customers = relationship("Customer", back_populates="shop")
    entries = relationship("Entry", back_populates="shop")


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    name_hi = Column(String(120), nullable=True)
    phone = Column(String(20), nullable=True)  # optional, used only for wa.me links
    language = Column(String(8), nullable=False, default="hi")
    created_at = Column(DateTime, default=utcnow, nullable=False)

    shop = relationship("Shop", back_populates="customers")
    entries = relationship("Entry", back_populates="customer")


class Entry(Base):
    """kind = credit (udhaar given) or payment (money received)."""

    __tablename__ = "entries"

    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    kind = Column(String(16), nullable=False)  # credit | payment
    amount = Column(Integer, nullable=False)  # whole rupees, validated > 0
    status = Column(String(16), nullable=False, default="active")  # active | undone
    source = Column(String(16), nullable=False, default="voice")  # voice | keypad
    transcript = Column(Text, nullable=True)
    confidence = Column(Float, nullable=False, default=1.0)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    undone_at = Column(DateTime, nullable=True)

    shop = relationship("Shop", back_populates="entries")
    customer = relationship("Customer", back_populates="entries")


class UtteranceLog(Base):
    """Audit trail for voice parses and corrections. Audio is never stored."""

    __tablename__ = "utterance_logs"

    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)
    transcript = Column(Text, nullable=False)
    alternatives = Column(Text, nullable=True)  # JSON string
    confidence = Column(Float, nullable=False, default=0.0)
    was_corrected = Column(Boolean, nullable=False, default=False)
    intent = Column(String(32), nullable=True)
    customer_id = Column(Integer, nullable=True)
    amount = Column(Integer, nullable=True)
    saved = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
