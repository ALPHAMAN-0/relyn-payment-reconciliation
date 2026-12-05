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
