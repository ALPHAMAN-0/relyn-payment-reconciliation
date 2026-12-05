"""Turn webhook deliveries into charges, refunds and disputes, and attach them to orders.

Webhooks arrive at least once and in any order, so: drop repeated event ids, sort by the
processor's own timestamp, and key every object by its own id (charge, refund, dispute).
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from recon.model import Charge, Dispute, Event, Order, Refund
from recon.parse import normalize_order_id


@dataclass(frozen=True)
class Ledger:
    charges: tuple[Charge, ...]
    refunds: tuple[Refund, ...]
    disputes: tuple[Dispute, ...]
    ignored: tuple[Event, ...] = ()  # test-mode events and types we do not reconcile
    duplicates: int = 0  # repeated deliveries dropped (for logs; not part of any result)


@dataclass(frozen=True)
class OrderActivity:
    """One order and everything the processor did for it."""

    order: Order
    charges: tuple[Charge, ...] = ()
    refunds: tuple[Refund, ...] = ()
    disputes: tuple[Dispute, ...] = ()

    @property
    def succeeded(self) -> tuple[Charge, ...]:
        return tuple(c for c in self.charges if c.succeeded)

    @property
    def failed(self) -> tuple[Charge, ...]:
        return tuple(c for c in self.charges if not c.succeeded)

    def processor_refunded(self) -> int:
        """Refunded at the processor in the order's currency, per its best evidence.

        Per charge, the larger of: the refund events we hold, and the processor's own
        running total. The second catches a refund whose notification never arrived.
        """
        per_charge: dict[str, list[Refund]] = defaultdict(list)
        for r in self.refunds:
            if r.currency == self.order.currency:
                per_charge[r.charge_id].append(r)
        return sum(
            max(sum(r.amount for r in rs), max(r.charge_refunded_total for r in rs))
            for rs in per_charge.values()
        )


@dataclass(frozen=True)
class Unmatched:
    """Processor activity that belongs to no order in the export."""

    charges: tuple[Charge, ...] = ()
    refunds: tuple[Refund, ...] = ()
    disputes: tuple[Dispute, ...] = ()


def build_ledger(events: Iterable[Event]) -> Ledger:
    unique: dict[str, Event] = {}
    duplicates = 0
    for event in events:
        if event.event_id in unique:
            duplicates += 1
        else:
            unique[event.event_id] = event

    charges: dict[str, Charge] = {}
    refunds: dict[str, Refund] = {}
    disputes: dict[str, Dispute] = {}
    ignored: list[Event] = []
    for event in sorted(unique.values(), key=lambda e: (e.created, e.event_id)):
        try:
            if not event.livemode:
                ignored.append(event)
            elif event.type in ("charge.succeeded", "charge.failed"):
                charge = _charge(event)
                charges[charge.charge_id] = charge  # the latest status of a charge wins
            elif event.type == "charge.refunded":
                refund = _refund(event)
                refunds.setdefault(refund.refund_id, refund)
            elif event.type == "charge.dispute.created":
                dispute = _dispute(event)
                disputes.setdefault(dispute.dispute_id, dispute)
            else:
                ignored.append(event)
        except KeyError as error:
            raise ValueError(
                f"event {event.event_id} ({event.type}) has no field {error}"
            ) from error
        except (TypeError, ValueError) as error:
            raise ValueError(f"event {event.event_id} ({event.type}): {error}") from error
    return Ledger(
        charges=tuple(charges.values()),
        refunds=tuple(refunds.values()),
        disputes=tuple(disputes.values()),
        ignored=tuple(ignored),
        duplicates=duplicates,
    )


def link(orders: Iterable[Order], ledger: Ledger) -> tuple[dict[str, OrderActivity], Unmatched]:
    """Attach processor activity to orders: payment intent first, then metadata order id."""
    orders = list(orders)
    by_payment_ref = {o.payment_ref: o.order_id for o in orders if o.payment_ref}
    known_ids = {o.order_id for o in orders}

    def owner(payment_intent: str, order_ref: str | None) -> str | None:
        if payment_intent in by_payment_ref:
            return by_payment_ref[payment_intent]
        return order_ref if order_ref in known_ids else None

    charges: dict[str | None, list[Charge]] = defaultdict(list)
    refunds: dict[str | None, list[Refund]] = defaultdict(list)
    disputes: dict[str | None, list[Dispute]] = defaultdict(list)
    for c in ledger.charges:
        charges[owner(c.payment_intent, c.order_ref)].append(c)
    for r in ledger.refunds:
        refunds[owner(r.payment_intent, r.order_ref)].append(r)
    for d in ledger.disputes:
        disputes[owner(d.payment_intent, d.order_ref)].append(d)

    unmatched = Unmatched(tuple(charges[None]), tuple(refunds[None]), tuple(disputes[None]))
    activity = {
        o.order_id: OrderActivity(
            order=o,
            charges=tuple(charges[o.order_id]),
            refunds=tuple(refunds[o.order_id]),
            disputes=tuple(disputes[o.order_id]),
        )
        for o in orders
    }
    return activity, unmatched


def _order_ref(obj: dict[str, Any]) -> str | None:
    return normalize_order_id((obj.get("metadata") or {}).get("order_id"))


def _charge(event: Event) -> Charge:
    obj = event.obj
    return Charge(
        charge_id=obj["id"],
        payment_intent=obj["payment_intent"],
        order_ref=_order_ref(obj),
        currency=obj["currency"].upper(),
        amount=int(obj["amount"]),
        fee=int(obj.get("fee") or 0),
        succeeded=event.type == "charge.succeeded",
        failure_code=obj.get("failure_code"),
        created=event.created,
        event_id=event.event_id,
    )


def _refund(event: Event) -> Refund:
    obj = event.obj
    # The event repeats the original charge's amount and fee; only refund.amount moved money.
    return Refund(
        refund_id=obj["refund"]["id"],
        charge_id=obj["id"],
        payment_intent=obj["payment_intent"],
        order_ref=_order_ref(obj),
        currency=obj["currency"].upper(),
        amount=int(obj["refund"]["amount"]),
        charge_refunded_total=int(obj.get("amount_refunded") or 0),
        created=event.created,
        event_id=event.event_id,
    )


def _dispute(event: Event) -> Dispute:
    obj = event.obj
    return Dispute(
        dispute_id=obj["id"],
        charge_id=obj["charge"],
        payment_intent=obj["payment_intent"],
        order_ref=_order_ref(obj),
        currency=obj["currency"].upper(),
        amount=int(obj["amount"]),
        fee=int(obj.get("fee") or 0),
        reason=obj.get("reason") or "unknown",
        status=obj.get("status") or "unknown",
        created=event.created,
        event_id=event.event_id,
    )
