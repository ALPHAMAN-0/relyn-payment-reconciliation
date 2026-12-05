"""Rules that compare each order with what the processor actually did.

Each rule is a small function from one order's activity to findings. To add or change a
rule, edit or append to ORDER_CHECKS.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal

from recon.config import FeeRule, Settings
from recon.findings import as_words, new_finding, when
from recon.ledger import Ledger, OrderActivity, Unmatched, link
from recon.model import Charge, Exposure, Finding, Order, Refund
from recon.money import contract_fee, exponent, fee_terms, fmt

UNPAID_STATUSES = ("pending", "failed", "cancelled")
PAID_STATUSES = ("paid", "partially_refunded", "refunded")

Check = Callable[[OrderActivity, Settings], list[Finding]]


def check_status(a: OrderActivity, s: Settings) -> list[Finding]:
    """Money moved for an unpaid order, or an order says paid but no money moved."""
    o, paid = a.order, a.succeeded
    if o.status in UNPAID_STATUSES and paid:
        kept = sum(c.amount for c in paid) - sum(r.amount for r in a.refunds)
        if kept <= 0:
            return []  # charged, then refunded in full: nothing left to fix
        evidence = [
            f"The order is '{as_words(o.status)}' (last updated {when(o.updated_at)}).",
            *(_charge_line(c, s) for c in paid),
            "The processor shows no refund." if not a.refunds else _refunded_line(a.refunds, s),
        ]
        if o.refunded:
            evidence.append(f"The books record {fmt(o.refunded, o.currency, s)} refunded.")
        return [
            new_finding(
                f"payment_on_{o.status}_order",
                o.order_id,
                paid[0].currency,
                kept,
                evidence,
                [o.payment_ref, *(c.charge_id for c in paid)],
                order_id=o.order_id,
            )
        ]
    if o.status in PAID_STATUSES and not paid:
        if a.failed:
            evidence = [
                f"The only payment attempt, charge {c.charge_id}, failed at {when(c.created)} "
                f"({c.failure_code or 'no reason given'})."
                for c in a.failed
            ]
        else:
            evidence = [f"No payment event was received for payment reference {o.payment_ref}."]
        evidence.append(f"The order was marked '{as_words(o.status)}' at {when(o.updated_at)}.")
        return [
            new_finding(
                "paid_without_payment",
                o.order_id,
                o.currency,
                o.amount,
                evidence,
                [o.payment_ref, *(c.charge_id for c in a.failed)],
                order_id=o.order_id,
            )
        ]
    return []


def check_duplicate_charge(a: OrderActivity, s: Settings) -> list[Finding]:
    """More than one successful charge for an order the books call paid."""
    o, paid = a.order, a.succeeded
    if o.status not in PAID_STATUSES or len(paid) < 2:
        return []  # an unpaid order's charges are all reported by check_status
    first = _main_charge(o, paid)
    extras = [c for c in paid if c is not first]
    extra = sum(c.amount for c in extras)
    returned = min(extra, _unrecorded_refunds(a))
    if returned == extra:
        return []  # the extra charge has already been refunded
    evidence = [
        f"The order expects one payment of {fmt(o.amount, o.currency, s)}; "
        f"the processor took {len(paid)}.",
        *(f"{_charge_line(c, s)} Payment intent {c.payment_intent}." for c in paid),
        f"The order's own payment reference is {o.payment_ref}, "
        f"so the extra charge is {', '.join(c.charge_id for c in extras)}.",
    ]
    if returned:
        evidence.append(f"The processor has already refunded {fmt(returned, o.currency, s)} of it.")
    return [
        new_finding(
            "duplicate_charge",
            o.order_id,
            extras[0].currency,
            extra - returned,
            evidence,
            [o.payment_ref, *(x for c in extras for x in (c.charge_id, c.payment_intent))],
            order_id=o.order_id,
        )
    ]


def check_amount(a: OrderActivity, s: Settings) -> list[Finding]:
    """The charge differs from the order in currency or in amount (orders the books call paid)."""
    o, paid = a.order, a.succeeded
    if o.status not in PAID_STATUSES or not paid:
        return []  # an unpaid order's charges are all reported by check_status
    c = _main_charge(o, paid)
    order_line = f"The order is for {fmt(o.amount, o.currency, s)}."
    refs = [o.payment_ref, c.charge_id]
    if c.currency != o.currency:
        evidence = [order_line, _charge_line(c, s)]
        if c.amount == o.amount:
            evidence.append(
                "Same figure, different currency: the checkout used the wrong currency."
            )
        exposure = (
            Exposure(o.currency, "book_correction", o.amount),
            Exposure(c.currency, "book_correction", c.amount),
        )
        return [
            new_finding(
                "currency_mismatch",
                o.order_id,
                o.currency,
                o.amount,
                evidence,
                refs,
                order_id=o.order_id,
                exposure=exposure,
            )
        ]
    if c.amount != o.amount:
        diff = c.amount - o.amount
        # Refunds the books do not record go to an extra charge first, then to the overcharge.
        returned = min(diff, max(0, _unrecorded_refunds(a) - _excess(a)[0])) if diff > 0 else 0
        if diff > 0 and returned == diff:
            return []  # the overcharge has already been refunded
        verdict = "overcharged" if diff > 0 else "undercharged"
        evidence = [
            order_line,
            _charge_line(c, s),
            f"The customer was {verdict} by {fmt(abs(diff), o.currency, s)}.",
        ]
        if returned:
            evidence.append(
                f"The processor has already refunded {fmt(returned, o.currency, s)} of the "
                "difference."
            )
        return [
            new_finding(
                "amount_mismatch",
                o.order_id,
                o.currency,
                abs(diff) - returned,
                evidence,
                refs,
                order_id=o.order_id,
                category="owed_to_customer" if diff > 0 else "not_collected",
            )
        ]
    return []


def check_refunds(a: OrderActivity, s: Settings) -> list[Finding]:
    """The books and the processor disagree on how much was refunded."""
    o = a.order
    if o.status in UNPAID_STATUSES and a.succeeded:
        return []  # check_status accounts for every charge and refund of an unpaid order
    at_processor = a.processor_refunded()
    if at_processor == o.refunded:
        return []
    books = (
        f"The books show '{as_words(o.status)}' with {fmt(o.refunded, o.currency, s)} refunded "
        f"(last updated {when(o.updated_at)})."
    )
    charge_ids = [c.charge_id for c in a.charges] + [r.charge_id for r in a.refunds]
    if at_processor > o.refunded:
        unrecorded = at_processor - o.refunded
        returned = min(unrecorded, sum(_excess(a)))
        missing = unrecorded - returned
        if not missing:
            return []  # those refunds only returned money charged beyond the order total
        evidence = [
            *(
                f"Refund {r.refund_id} for {fmt(r.amount, r.currency, s)} at {when(r.created)}."
                for r in a.refunds
            ),
            books,
        ]
        if returned:
            evidence.append(
                f"{fmt(returned, o.currency, s)} of these refunds returned money charged beyond "
                f"the order total, so {fmt(missing, o.currency, s)} is missing from the books."
            )
        if o.refunded + missing >= o.amount and o.status != "refunded":
            evidence.append("The order was refunded in full, so it should say 'refunded'.")
        return [
            new_finding(
                "refund_not_in_books",
                o.order_id,
                o.currency,
                missing,
                evidence,
                [o.payment_ref, *(r.refund_id for r in a.refunds), *charge_ids],
                order_id=o.order_id,
            )
        ]
    evidence = [
        books,
        "The processor shows no refund for this order."
        if not a.refunds
        else f"The processor shows only {fmt(at_processor, o.currency, s)} refunded.",
    ]
    return [
        new_finding(
            "refund_not_at_processor",
            o.order_id,
            o.currency,
            o.refunded - at_processor,
            evidence,
            [o.payment_ref, *charge_ids],
            order_id=o.order_id,
        )
    ]


def check_refund_events(a: OrderActivity, s: Settings) -> list[Finding]:
    """The processor's running refund total is higher than the refund events we hold."""
    per_charge: dict[str, list[Refund]] = defaultdict(list)
    for r in a.refunds:
        per_charge[r.charge_id].append(r)
    found = []
    for charge_id, refunds in per_charge.items():
        reported = max(r.charge_refunded_total for r in refunds)
        held = sum(r.amount for r in refunds)
        if reported <= held:
            continue
        currency = refunds[0].currency
        evidence = [
            f"The processor's running refund total for charge {charge_id} reached "
            f"{fmt(reported, currency, s)}.",
            f"The refund notifications received add up to {fmt(held, currency, s)} "
            f"({', '.join(r.refund_id for r in refunds)}).",
        ]
        found.append(
            new_finding(
                "refund_events_incomplete",
                charge_id,
                currency,
                reported - held,
                evidence,
                [charge_id, *(r.refund_id for r in refunds)],
                order_id=a.order.order_id,
                label=f"Charge {charge_id} on order {a.order.order_id}",
            )
        )
    return found


def check_disputes(a: OrderActivity, s: Settings) -> list[Finding]:
    """A customer disputed a payment: the processor takes the amount plus a fee."""
    if not a.disputes:
        return []
    o = a.order
    evidence = []
    for d in a.disputes:
        evidence += [
            f"Dispute {d.dispute_id} on charge {d.charge_id} opened {when(d.created)}: "
            f"reason '{d.reason}', status '{d.status}'.",
            f"The processor took back {fmt(d.amount, d.currency, s)} plus a "
            f"{fmt(d.fee, d.currency, s)} dispute fee.",
        ]
    evidence.append(f"The order still says '{as_words(o.status)}' in the books.")
    return [
        new_finding(
            "dispute_opened",
            o.order_id,
            a.disputes[0].currency,
            sum(d.amount + d.fee for d in a.disputes),
            evidence,
            [o.payment_ref, *(x for d in a.disputes for x in (d.dispute_id, d.charge_id))],
            order_id=o.order_id,
        )
    ]


ORDER_CHECKS: list[Check] = [
    check_status,
    check_duplicate_charge,
    check_amount,
    check_refunds,
    check_refund_events,
    check_disputes,
]


def check_fees(charges: Iterable[Charge], owner: Mapping[str, str], s: Settings) -> list[Finding]:
    """Each successful charge's fee against the contract, in the currency actually charged."""
    found = []
    for c in charges:
        if not c.succeeded:
            continue
        expected = contract_fee(c.amount, c.currency, s)
        if c.fee == expected:
            continue
        rule = s.fees[c.currency]
        oid = owner.get(c.charge_id)
        evidence = [
            _charge_line(c, s),
            f"Fee taken: {fmt(c.fee, c.currency, s)}. The contract "
            f"({fee_terms(rule, c.currency)}) gives {fmt(expected, c.currency, s)}.",
        ]
        if c.amount:
            fixed = rule.fixed.scaleb(exponent(c.currency, s))
            applied = ((c.fee - fixed) * 100 / c.amount).quantize(Decimal("0.1"))
            evidence.append(
                "The fee taken works out at about "
                f"{fee_terms(FeeRule(applied, rule.fixed), c.currency)}."
            )
        found.append(
            new_finding(
                "fee_above_contract" if c.fee > expected else "fee_below_contract",
                c.charge_id,
                c.currency,
                abs(c.fee - expected),
                evidence,
                [c.charge_id, c.payment_intent],
                order_id=oid,
                label=f"Charge {c.charge_id}" + (f" on order {oid}" if oid else ""),
            )
        )
    return found


def check_unmatched(u: Unmatched, s: Settings) -> list[Finding]:
    """Processor activity that belongs to no order. Failed charges moved no money."""
    found = []
    for c in u.charges:
        if not c.succeeded:
            continue
        reference = (
            f"its order reference {c.order_ref} is not in the orders export"
            if c.order_ref
            else "it carries no order reference"
        )
        evidence = [
            _charge_line(c, s),
            f"Its payment intent {c.payment_intent} is on no order, and {reference}.",
        ]
        found.append(
            new_finding(
                "unmatched_charge",
                c.charge_id,
                c.currency,
                c.amount,
                evidence,
                [c.charge_id, c.payment_intent, c.order_ref],
                label=f"Charge {c.charge_id}",
            )
        )
    for r in u.refunds:
        evidence = [
            f"Refund {r.refund_id} for {fmt(r.amount, r.currency, s)} on charge {r.charge_id} "
            f"at {when(r.created)} matches no order."
        ]
        found.append(
            new_finding(
                "unmatched_refund",
                r.refund_id,
                r.currency,
                r.amount,
                evidence,
                [r.refund_id, r.charge_id, r.payment_intent, r.order_ref],
                label=f"Refund {r.refund_id}",
            )
        )
    for d in u.disputes:
        evidence = [
            f"Dispute {d.dispute_id} for {fmt(d.amount, d.currency, s)} plus a "
            f"{fmt(d.fee, d.currency, s)} fee on charge {d.charge_id} matches no order."
        ]
        found.append(
            new_finding(
                "unmatched_dispute",
                d.dispute_id,
                d.currency,
                d.amount + d.fee,
                evidence,
                [d.dispute_id, d.charge_id, d.payment_intent, d.order_ref],
                label=f"Dispute {d.dispute_id}",
            )
        )
    return found


def find_order_discrepancies(orders: Iterable[Order], ledger: Ledger, s: Settings) -> list[Finding]:
    """Step 1 of the brief: every order explained by events, every event by an order."""
    activity, unmatched = link(orders, ledger)
    found = [f for a in activity.values() for check in ORDER_CHECKS for f in check(a, s)]
    owner = {c.charge_id: oid for oid, a in activity.items() for c in a.charges}
    found += check_fees(ledger.charges, owner, s)
    found += check_unmatched(unmatched, s)
    return found


def _excess(a: OrderActivity) -> tuple[int, int]:
    """Money taken beyond the order total, in its currency: (extra charges, overcharge).

    For an order the books do not call paid, every charge is extra.
    """
    o = a.order
    paid = tuple(c for c in a.succeeded if c.currency == o.currency)
    if not paid:
        return 0, 0
    if o.status not in PAID_STATUSES:
        return sum(c.amount for c in paid), 0
    main = _main_charge(o, paid)
    return sum(c.amount for c in paid if c is not main), max(0, main.amount - o.amount)


def _unrecorded_refunds(a: OrderActivity) -> int:
    """Refunded at the processor but not recorded in the books."""
    return max(0, a.processor_refunded() - a.order.refunded)


def _main_charge(o: Order, paid: tuple[Charge, ...]) -> Charge:
    """The charge on the order's own payment reference, else the earliest."""
    return next((c for c in paid if c.payment_intent == o.payment_ref), paid[0])


def _charge_line(c: Charge, s: Settings) -> str:
    return (
        f"Charge {c.charge_id} for {fmt(c.amount, c.currency, s)} succeeded at {when(c.created)}."
    )


def _refunded_line(refunds: tuple[Refund, ...], s: Settings) -> str:
    total = sum(r.amount for r in refunds)
    return f"Refunded so far: {fmt(total, refunds[0].currency, s)}."
