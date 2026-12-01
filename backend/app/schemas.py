"""Pydantic request/response models."""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator


Intent = Literal[
    "add_credit",
    "record_payment",
    "balance_query",
    "daily_summary",
    "send_reminder",
    "undo",
]
Tone = Literal["gentle", "firm", "festival"]
Lang = Literal["hi", "en", "auto"]


class Alternative(BaseModel):
    transcript: str = Field(min_length=1, max_length=500)
    confidence: float = Field(default=1.0, ge=0, le=1)


class ParseRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=500)
    alternatives: list[Alternative] = Field(default_factory=list, max_length=3)
    confidence: Optional[float] = Field(default=None, ge=0, le=1)
    language: Lang = "auto"
    # Set only after the shopkeeper taps a clarification option.
    resolved_amount: Optional[int] = Field(default=None, gt=0, le=10_000_000)
    resolved_customer_id: Optional[int] = None
    resolved_intent: Optional[Intent] = None

    @field_validator("transcript")
    @classmethod
    def strip_transcript(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("transcript cannot be blank")
        return value


class CustomerRef(BaseModel):
    id: int
    name: str
    name_hi: Optional[str] = None
    score: float = 1.0


class ClarificationOption(BaseModel):
    label: str
    kind: Literal["amount", "customer", "create_customer", "intent", "repeat"]
    value: Optional[int | str] = None
    customer_id: Optional[int] = None


class Clarification(BaseModel):
    type: Literal["amount", "customer", "new_customer", "intent", "repeat"]
    question: str
    options: list[ClarificationOption] = Field(default_factory=list)


class ParseResponse(BaseModel):
    transcript: str
    intent: Optional[Intent] = None
    customer: Optional[CustomerRef] = None
    candidates: list[CustomerRef] = Field(default_factory=list)
    proposed_customer: Optional[str] = None
    amount: Optional[int] = None
    confidence: float
    reply_lang: Literal["hi", "en"]
    reply_text: str
    should_save: bool
    needs_clarification: bool
    clarification: Optional[Clarification] = None
    missing: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    data: Optional[dict[str, Any]] = None


class EntryCreate(BaseModel):
    intent: Literal["add_credit", "record_payment"]
    customer_id: int
    amount: int = Field(gt=0, le=10_000_000)
    confidence: float = Field(default=1.0, ge=0, le=1)
    transcript: str = Field(default="", max_length=500)
    alternatives: list[str] = Field(default_factory=list, max_length=3)
    was_corrected: bool = False
    source: Literal["voice", "keypad"] = "voice"


class EntryOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    type: Literal["credit", "payment"]
    amount: int
    status: str
    source: str
    confidence: float
    transcript: Optional[str] = None
    created_at: datetime
    undone_at: Optional[datetime] = None
    balance_after: int


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    name_hi: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    language: Literal["hi", "en"] = "hi"
    whatsapp_opt_in: bool = False

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return value.strip()


class CustomerOut(BaseModel):
    id: int
    name: str
    name_hi: Optional[str] = None
    phone: Optional[str] = None
    language: str
    balance: int
    whatsapp_opt_in: bool = False


class BalanceOut(BaseModel):
    customer_id: int
    customer_name: str
    balance: int
    credit_total: int
    payment_total: int


class SummaryOut(BaseModel):
    date: str
    credit_total: int
    payment_total: int
    net_change: int
    entry_count: int
    entries: list[EntryOut]


class ReminderRequest(BaseModel):
    customer_id: int
    tone: Tone = "gentle"
    language: Lang = "auto"


class ReminderOut(BaseModel):
    customer_id: int
    customer_name: str
    balance: int
    tone: Tone
    language: Literal["hi", "en"]
    message: str
    wa_link: str
    auto_send: bool = False


class ConsentUpdate(BaseModel):
    whatsapp_opt_in: bool
