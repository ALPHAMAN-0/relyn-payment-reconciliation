"""Plain data. Amounts are ints of minor units; timestamps are timezone-aware UTC."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

ORDER_STATUSES = frozenset(
    {"pending", "paid", "failed", "cancelled", "partially_refunded", "refunded"}
)


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_id: str
    created_at: datetime
    updated_at: datetime
    currency: str
    amount: int
    status: str
    refunded: int
    payment_ref: str | None


@dataclass(frozen=True)
class Event:
    """One processor webhook exactly as received. ledger.py decides what it means."""

    event_id: str
    type: str
    created: datetime
    livemode: bool
    raw: dict[str, Any]

    @property
    def obj(self) -> dict[str, Any]:
        obj: dict[str, Any] = self.raw["data"]["object"]
        return obj


@dataclass(frozen=True)
class BankLine:
    value_date: date
    reference: str
    description: str
    currency: str
    amount: int
    # 1 for the first copy of a line in a statement, 2 for an exact repeat, and so on.
    occurrence: int


@dataclass(frozen=True)
class Charge:
    charge_id: str
    payment_intent: str
    order_ref: str | None  # normalised metadata.order_id
    currency: str
    amount: int
    fee: int
    succeeded: bool
    failure_code: str | None
    created: datetime
    event_id: str


@dataclass(frozen=True)
class Refund:
    refund_id: str
    charge_id: str
    payment_intent: str
    order_ref: str | None
    currency: str
    amount: int
    # The processor's running total refunded on the charge, as of this event.
    charge_refunded_total: int
    created: datetime
    event_id: str


@dataclass(frozen=True)
class Dispute:
    dispute_id: str
    charge_id: str
    payment_intent: str
    order_ref: str | None
    currency: str
    amount: int
    fee: int
    reason: str
    status: str
    created: datetime
    event_id: str


@dataclass(frozen=True)
class Exposure:
    """Money at stake in one currency, filed under one category (see findings.CATEGORIES)."""

    currency: str
    category: str
    amount: int


@dataclass(frozen=True)
class Finding:
    type: str
    key: str  # what the finding is about: an order id, charge id, bank reference or payout day
    currency: str
    amount: int  # money at stake, minor units of `currency`
    exposure: tuple[Exposure, ...]
    evidence: tuple[str, ...]
    refs: tuple[str, ...]  # every id involved, so the finance team can look each one up
    order_id: str | None = None
    related: tuple[str, ...] = ()
    label: str = ""  # how a person names it: "Order ORD-100008", "USD payout for 2 Apr 2026"

    @property
    def id(self) -> str:
        return f"{self.type}:{self.key}"
