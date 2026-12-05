"""One reconciliation run: orders, processor events and bank lines in, a Report out.

Pure and deterministic. The same facts give the same report whatever order they arrive
in, however many times they are repeated, and whatever time zone the machine is in.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from recon.checked import Checks, checked_and_fine
from recon.checks import find_order_discrepancies
from recon.config import Settings
from recon.findings import RECORDS_ONLY, importance
from recon.ledger import build_ledger
from recon.model import BankLine, Event, Finding, Order
from recon.payouts import (
    PayoutMatch,
    expected_payouts,
    explain_gaps,
    match_payouts,
    payout_findings,
)


@dataclass(frozen=True)
class Report:
    findings: tuple[Finding, ...]  # most urgent first
    payouts: tuple[PayoutMatch, ...]  # by currency, then activity day
    exposure: dict[str, dict[str, int]]  # currency -> category -> minor units; {} when clean
    checks: Checks
    counts: dict[str, int]  # distinct orders, processor events and bank lines reconciled

    def total(self, currency: str) -> int:
        return sum(self.exposure[currency].values())

    def cash_at_risk(self, currency: str) -> int:
        """Money owed, missing or to recover: everything except records-only corrections."""
        return sum(v for k, v in self.exposure[currency].items() if k not in RECORDS_ONLY)

    @property
    def period(self) -> tuple[date, date] | None:
        """First and last payout day covered."""
        days = [m.activity_date for m in self.payouts]
        return (min(days), max(days)) if days else None


def reconcile(
    orders: Iterable[Order],
    events: Iterable[Event],
    bank: Iterable[BankLine],
    s: Settings,
) -> Report:
    order_list = latest_orders(orders)
    event_list = unique_events(events)
    statement = unique_bank_lines(bank)
    ledger = build_ledger(event_list)

    # Step 1 of the brief: orders against the processor. Step 2: the processor against the bank.
    findings = find_order_discrepancies(order_list, ledger, s)
    matches = match_payouts(expected_payouts(ledger, s), statement, s)
    findings, matches = explain_gaps(findings, matches, order_list, s)
    findings = sorted(findings + payout_findings(matches, s), key=importance)

    currencies = (
        {o.currency for o in order_list}
        | {c.currency for c in ledger.charges}
        | {b.currency for b in statement}
    )
    return Report(
        findings=tuple(findings),
        payouts=tuple(matches),
        exposure=exposure_by_currency(findings, currencies),
        checks=checked_and_fine(order_list, event_list, ledger, matches, findings, s),
        counts={
            "orders": len(order_list),
            "processor_events": len(event_list),
            "bank_lines": len(statement),
        },
    )


def latest_orders(orders: Iterable[Order]) -> list[Order]:
    """One row per order id, the most recently updated: the same rule as the database upsert."""
    latest: dict[str, Order] = {}
    for o in orders:
        kept = latest.get(o.order_id)
        if kept is None or o.updated_at >= kept.updated_at:
            latest[o.order_id] = o
    return sorted(latest.values(), key=lambda o: o.order_id)


def unique_events(events: Iterable[Event]) -> list[Event]:
    """Webhooks arrive at least once: keep one delivery per event id, in processor time order."""
    first: dict[str, Event] = {}
    for e in events:
        first.setdefault(e.event_id, e)
    return sorted(first.values(), key=lambda e: (e.created, e.event_id))


def unique_bank_lines(lines: Iterable[BankLine]) -> list[BankLine]:
    """Reading a statement twice adds nothing. A line repeated within one statement is kept,
    as occurrence 2 (see parse.read_bank_lines), because the statement really lists it twice."""
    first: dict[tuple[date, str, str, int, int], BankLine] = {}
    for b in lines:
        first.setdefault((b.value_date, b.reference, b.currency, b.amount, b.occurrence), b)
    return [first[key] for key in sorted(first)]


def exposure_by_currency(
    findings: Iterable[Finding], currencies: Iterable[str]
) -> dict[str, dict[str, int]]:
    """Money at stake per currency and category. Each currency stands alone: no FX."""
    totals: dict[str, dict[str, int]] = {c: {} for c in currencies}
    for f in findings:
        for e in f.exposure:
            per_category = totals.setdefault(e.currency, {})
            per_category[e.category] = per_category.get(e.category, 0) + e.amount
    return {c: dict(sorted(per.items())) for c, per in sorted(totals.items())}
