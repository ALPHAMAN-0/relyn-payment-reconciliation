"""Things in the data that look wrong but are not: the "Checked and fine" part of the report.

Each number is counted from the data, so the finance lead can see what was checked, not
only what went wrong. None of them depends on the order the files list things in, or on
how many times a file was read.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from typing import TypedDict

from recon.checks import UNPAID_STATUSES
from recon.config import Settings
from recon.ledger import Ledger, OrderActivity, link
from recon.model import Event, Finding, Order
from recon.money import contract_fee, exact_fee
from recon.parse import normalize_order_id
from recon.payouts import PayoutMatch, activity_date

HALF = Decimal("0.5")


class Checks(TypedDict):
    retried_payments: int  # orders with a declined attempt, then one successful charge
    cleaned_order_ids: int  # events whose order id needed trimming or upper-casing to match
    late_evening_payments: int  # payments made on a later calendar day in Dublin than in UTC
    half_cent_fees: tuple[int, int]  # (fees of exactly x.5 cents, of which processor agrees)
    same_amount_payouts: tuple[tuple[str, int, tuple[str, ...]], ...]  # (currency, amount, days)
    multi_part_refunds: int  # orders refunded in several parts that add up
    weekend_payouts: int  # matched payouts that reached the bank on a Saturday or Sunday
    unpaid_orders: dict[str, int]  # orders not paid (cancelled, failed, pending) that took no money


def checked_and_fine(
    orders: Sequence[Order],
    events: Iterable[Event],
    ledger: Ledger,
    matches: Sequence[PayoutMatch],
    findings: Iterable[Finding],
    s: Settings,
) -> Checks:
    """Count the traps that were handled. `events` must already be one per event id."""
    flagged = {f.order_id for f in findings if f.order_id}
    activity, _ = link(orders, ledger)
    fine = [a for order_id, a in activity.items() if order_id not in flagged]
    paid = [c for c in ledger.charges if c.succeeded]
    half = [c for c in paid if _ends_in_half(exact_fee(c.amount, c.currency, s))]

    same: dict[tuple[str, int], list[date]] = defaultdict(list)
    for m in matches:
        if m.status == "matched" and m.bank_amount is not None:
            same[(m.currency, m.bank_amount)].append(m.activity_date)

    unpaid = Counter(a.order.status for a in fine if a.order.status in UNPAID_STATUSES)
    return Checks(
        retried_payments=sum(1 for a in fine if _retried(a)),
        cleaned_order_ids=sum(1 for e in events if _order_id_needed_cleaning(e)),
        late_evening_payments=sum(
            1
            for c in paid
            if c.created.astimezone(s.books_tz).date() != activity_date(c.created, s)
        ),
        half_cent_fees=(
            len(half),
            sum(1 for c in half if c.fee == contract_fee(c.amount, c.currency, s)),
        ),
        same_amount_payouts=tuple(
            (currency, amount, tuple(d.isoformat() for d in sorted(days)))
            for (currency, amount), days in sorted(same.items())
            if len(days) > 1
        ),
        multi_part_refunds=sum(1 for a in fine if len(a.refunds) > 1),
        weekend_payouts=sum(
            1 for m in matches if m.status == "matched" and m.value_date.weekday() >= 5
        ),
        unpaid_orders=dict(sorted(unpaid.items())),
    )


def _retried(a: OrderActivity) -> bool:
    """A declined attempt, then a successful one."""
    failed, succeeded = a.failed, a.succeeded
    return bool(failed and succeeded) and min(c.created for c in failed) < min(
        c.created for c in succeeded
    )


def _order_id_needed_cleaning(e: Event) -> bool:
    raw = (e.obj.get("metadata") or {}).get("order_id")
    return e.livemode and bool(raw) and raw != normalize_order_id(raw)


def _ends_in_half(fee: Decimal) -> bool:
    return fee - fee.to_integral_value(rounding=ROUND_FLOOR) == HALF
