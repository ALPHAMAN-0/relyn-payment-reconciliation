"""What each kind of discrepancy means for the finance team.

Titles, severities, money categories and recommended actions live here and only here,
so the wording can change without touching the rules that detect the problems.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime

from recon.model import Exposure, Finding


@dataclass(frozen=True)
class FindingType:
    title: str
    severity: str  # high | medium | low
    category: str  # default exposure category, a key of CATEGORIES
    action: str


SEVERITIES = ("high", "medium", "low")

CATEGORIES: dict[str, str] = {
    "owed_to_customer": "Owed back to customers",
    "not_collected": "Sold but never collected",
    "payout_not_received": "Payouts that never reached the bank",
    "under_dispute": "Taken back in customer disputes",
    "fee_recovery": "Fees to claim back from the processor",
    "unidentified_funds": "Money we cannot yet explain",
    "book_correction": "Records to correct (the cash itself is right)",
}

TYPES: dict[str, FindingType] = {
    "payment_on_cancelled_order": FindingType(
        title="Customer charged for a cancelled order",
        severity="high",
        category="owed_to_customer",
        action="Refund the customer, unless the booking was delivered after all, in which case "
        "reinstate the order. Ask engineering why cancelling did not refund the payment.",
    ),
    "payment_on_pending_order": FindingType(
        title="Customer paid, but the order still says pending",
        severity="medium",
        category="book_correction",
        action="Mark the order as paid and make sure the customer has their booking. Ask "
        "engineering why the payment did not update the order.",
    ),
    "payment_on_failed_order": FindingType(
        title="Customer charged for an order marked as failed",
        severity="high",
        category="owed_to_customer",
        action="Confirm the booking and mark the order paid, or refund the customer.",
    ),
    "paid_without_payment": FindingType(
        title="Order marked as paid, but no money was collected",
        severity="high",
        category="not_collected",
        action="Do not count this as revenue. Ask the customer to pay or cancel the booking. "
        "Ask engineering why the order was marked paid.",
    ),
    "amount_mismatch": FindingType(
        title="Customer charged a different amount from the order total",
        severity="high",
        category="owed_to_customer",
        action="Refund the difference (or collect it, if the customer paid too little) and "
        "correct the order. Ask engineering how the charge amount was calculated.",
    ),
    "currency_mismatch": FindingType(
        title="Customer charged in a different currency from the order",
        severity="medium",
        category="book_correction",
        action="Record the payment in the currency actually received and agree with the "
        "customer whether the price stands. Ask engineering to fix the checkout currency.",
    ),
    "duplicate_charge": FindingType(
        title="Customer charged twice for one order",
        severity="high",
        category="owed_to_customer",
        action="Refund the extra charge. Ask engineering to block double payment at checkout.",
    ),
    "unmatched_charge": FindingType(
        title="Money received that matches no order",
        severity="medium",
        category="unidentified_funds",
        action="Look the charge up in the processor dashboard to find the customer. If the order "
        "is missing from our export, restore it; if not, refund the charge.",
    ),
    "unmatched_refund": FindingType(
        title="Refund paid out that matches no order",
        severity="medium",
        category="unidentified_funds",
        action="Look the refund up in the processor dashboard and find the order it belongs to.",
    ),
    "unmatched_dispute": FindingType(
        title="Dispute on a payment that matches no order",
        severity="high",
        category="under_dispute",
        action="Look the dispute up in the processor dashboard, find the order and respond "
        "before the deadline.",
    ),
    "refund_not_in_books": FindingType(
        title="Refund made, but not recorded in the books",
        severity="medium",
        category="book_correction",
        action="Record the refund against the order: revenue is overstated by this amount. Ask "
        "engineering why the refund did not update the order.",
    ),
    "refund_not_at_processor": FindingType(
        title="Refund in the books, but the processor shows none",
        severity="high",
        category="owed_to_customer",
        action="Check the processor dashboard. If no refund was made, refund the customer now; "
        "if it was, record the missing refund.",
    ),
    "refund_event_missing": FindingType(
        title="Refund made, but its notification never reached our system",
        severity="low",
        category="book_correction",
        action="No money is missing: the bank payout confirms the refund went out. Ask "
        "engineering to add the missing refund record and find out why the webhook was lost.",
    ),
    "refund_events_incomplete": FindingType(
        title="Processor refunded more than the refund notifications we received",
        severity="medium",
        category="book_correction",
        action="Download the refunds for this charge from the processor dashboard and record "
        "the missing one(s).",
    ),
    "dispute_opened": FindingType(
        title="Customer disputed a payment (chargeback)",
        severity="high",
        category="under_dispute",
        action="Send evidence to the processor before the response deadline. The amount and the "
        "dispute fee have already been taken; mark the order as disputed.",
    ),
    "fee_above_contract": FindingType(
        title="Processor fee above the contracted rate",
        severity="low",
        category="fee_recovery",
        action="Claim the difference back from the processor, quoting the charge ids.",
    ),
    "fee_below_contract": FindingType(
        title="Processor fee below the contracted rate",
        severity="low",
        category="book_correction",
        action="Expect the processor to claim the difference later; confirm the fee schedule.",
    ),
    "duplicate_bank_line": FindingType(
        title="Same bank transfer listed twice in the statement",
        severity="medium",
        category="unidentified_funds",
        action="Check the live bank balance. If the money arrived once (most likely: the "
        "reference is identical), delete the duplicate line from the cash book. If it arrived "
        "twice, tell the processor.",
    ),
    "payout_missing": FindingType(
        title="Expected payout never reached the bank",
        severity="high",
        category="payout_not_received",
        action="Ask the processor for this payout's status and trace number: it may have "
        "failed, been held, or gone to another account.",
    ),
    "payout_amount_mismatch": FindingType(
        title="Payout amount differs from the processor activity behind it",
        severity="high",
        category="payout_not_received",
        action="Ask the processor for the payout breakdown and compare it line by line with "
        "the charges, refunds and disputes listed here.",
    ),
    "unexpected_bank_line": FindingType(
        title="Bank received a payout we cannot account for",
        severity="medium",
        category="unidentified_funds",
        action="Ask the processor what this payout covers before treating it as income.",
    ),
}


def new_finding(
    type_: str,
    key: str,
    currency: str,
    amount: int,
    evidence: Iterable[str],
    refs: Iterable[str | None] = (),
    *,
    order_id: str | None = None,
    category: str | None = None,
    exposure: Iterable[Exposure] | None = None,
) -> Finding:
    """Build a finding; by default all of `amount` is exposure under the type's category."""
    spec = TYPES[type_]
    lines = (
        tuple(exposure)
        if exposure is not None
        else (Exposure(currency, category or spec.category, amount),)
    )
    ids = dict.fromkeys(i for i in (order_id, *refs) if i)  # unique, order kept
    return Finding(
        type=type_,
        key=key,
        currency=currency,
        amount=amount,
        exposure=lines,
        evidence=tuple(evidence),
        refs=tuple(ids),
        order_id=order_id,
    )


def when(moment: datetime) -> str:
    """'23 Mar 2026 09:03 UTC'. Every time shown to the finance team is UTC."""
    utc = moment.astimezone(UTC)
    return f"{utc.day} {utc:%b %Y %H:%M} UTC"


def day(d: date) -> str:
    """'30 Mar 2026': unambiguous, unlike 30/03 vs 03/30."""
    return f"{d.day} {d:%b %Y}"
