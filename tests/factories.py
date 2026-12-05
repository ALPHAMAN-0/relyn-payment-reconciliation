"""Small builders for hand-made orders and webhook events used by unit tests."""

from datetime import UTC, datetime
from typing import Any

from recon.config import DEFAULT_SETTINGS
from recon.model import BankLine, Event, Order
from recon.money import contract_fee
from recon.parse import parse_event


def utc(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)


def order(
    order_id: str = "ORD-1",
    status: str = "paid",
    amount: int = 10000,
    currency: str = "EUR",
    refunded: int = 0,
    payment_ref: str | None = "pi_1",
    created: str = "2026-03-23 10:00",
    updated: str | None = None,
) -> Order:
    return Order(
        order_id=order_id,
        customer_id="CUS-1",
        created_at=utc(created),
        updated_at=utc(updated or created),
        currency=currency,
        amount=amount,
        status=status,
        refunded=refunded,
        payment_ref=payment_ref,
    )


def _event(event_id: str, type_: str, at: str, obj: dict[str, Any], live: bool = True) -> Event:
    return parse_event(
        {
            "id": event_id,
            "type": type_,
            "created": int(utc(at).timestamp()),
            "livemode": live,
            "data": {"object": obj},
        }
    )


def charge(
    event_id: str = "evt_c1",
    charge_id: str = "ch_1",
    pi: str = "pi_1",
    order_id: str | None = "ORD-1",
    amount: int = 10000,
    currency: str = "eur",
    fee: int | None = None,
    succeeded: bool = True,
    at: str = "2026-03-23 10:01",
    live: bool = True,
) -> Event:
    if fee is None:
        fee = contract_fee(amount, currency.upper(), DEFAULT_SETTINGS) if succeeded else 0
    obj: dict[str, Any] = {
        "id": charge_id,
        "object": "charge",
        "payment_intent": pi,
        "amount": amount,
        "currency": currency,
        "status": "succeeded" if succeeded else "failed",
        "fee": fee,
        "amount_refunded": 0,
        "metadata": {"order_id": order_id} if order_id is not None else {},
    }
    if not succeeded:
        obj["failure_code"] = "card_declined"
    type_ = "charge.succeeded" if succeeded else "charge.failed"
    return _event(event_id, type_, at, obj, live)


def refund(
    event_id: str = "evt_r1",
    refund_id: str = "re_1",
    amount: int = 3000,
    refunded_total: int | None = None,
    charge_id: str = "ch_1",
    pi: str = "pi_1",
    order_id: str | None = "ORD-1",
    charge_amount: int = 10000,
    currency: str = "eur",
    at: str = "2026-03-24 12:00",
) -> Event:
    # Like the real export, a refund event repeats the original charge's amount and fee.
    obj = {
        "id": charge_id,
        "object": "charge",
        "payment_intent": pi,
        "amount": charge_amount,
        "currency": currency,
        "status": "succeeded",
        "fee": contract_fee(charge_amount, currency.upper(), DEFAULT_SETTINGS),
        "amount_refunded": refunded_total if refunded_total is not None else amount,
        "metadata": {"order_id": order_id} if order_id is not None else {},
        "refund": {"id": refund_id, "amount": amount},
    }
    return _event(event_id, "charge.refunded", at, obj)


def dispute(
    event_id: str = "evt_d1",
    dispute_id: str = "dp_1",
    amount: int = 10000,
    fee: int = 1500,
    charge_id: str = "ch_1",
    pi: str = "pi_1",
    order_id: str | None = "ORD-1",
    currency: str = "eur",
    at: str = "2026-03-25 09:00",
) -> Event:
    obj = {
        "id": dispute_id,
        "object": "dispute",
        "charge": charge_id,
        "payment_intent": pi,
        "amount": amount,
        "currency": currency,
        "fee": fee,
        "reason": "fraudulent",
        "status": "needs_response",
        "metadata": {"order_id": order_id} if order_id is not None else {},
    }
    return _event(event_id, "charge.dispute.created", at, obj)


def bank_line(
    value_date: str = "2026-03-25",
    amount: int = 9825,
    currency: str = "EUR",
    reference: str = "TRF1",
    occurrence: int = 1,
) -> BankLine:
    return BankLine(
        value_date=datetime.strptime(value_date, "%Y-%m-%d").replace(tzinfo=UTC).date(),
        reference=reference,
        description=f"STRIPE PAYOUT {currency}",
        currency=currency,
        amount=amount,
        occurrence=occurrence,
    )
