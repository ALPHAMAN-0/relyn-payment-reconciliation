"""Step 2 of the brief: processor activity against the bank.

The processor pays out once per currency per payout day (UTC), net of fees, and the money
lands `payout_lag_days` calendar days later. Each expected payout is rebuilt from the
events and paired with the bank statement.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta

from recon.config import Settings
from recon.findings import count, day, new_finding
from recon.ledger import Ledger
from recon.model import BankLine, Exposure, Finding, Order
from recon.money import fmt


@dataclass(frozen=True)
class ExpectedPayout:
    currency: str
    activity_date: date
    value_date: date
    amount: int  # charges - fees - refunds - (disputes + dispute fees)
    gross: int = 0
    fees: int = 0
    refunded: int = 0
    disputed: int = 0
    charges: tuple[str, ...] = ()
    refunds: tuple[str, ...] = ()
    disputes: tuple[str, ...] = ()


# How a day's expected payout compares with the bank statement, best outcome first.
PAYOUT_STATUSES = ("matched", "explained", "amount_mismatch", "missing", "unexpected")


@dataclass(frozen=True)
class PayoutMatch:
    currency: str
    activity_date: date
    value_date: date
    status: str  # one of PAYOUT_STATUSES
    expected: int | None  # None: the bank line has no processor activity behind it
    bank_amount: int | None  # None: nothing arrived
    references: tuple[str, ...] = ()
    duplicate_references: tuple[str, ...] = ()
    explained_by: str | None = None
    payout: ExpectedPayout | None = None

    @property
    def key(self) -> str:
        return f"{self.currency}:{self.activity_date.isoformat()}"

    @property
    def difference(self) -> int:
        """Bank minus expected: negative when the bank received less."""
        return (self.bank_amount or 0) - (self.expected or 0)


def activity_date(moment: datetime, s: Settings) -> date:
    """The payout day an activity belongs to: its calendar day in the payout time zone."""
    return moment.astimezone(s.payout_tz).date()


def settle_date(activity: date, s: Settings) -> date:
    """The day a payout reaches the bank. Keep in step with `activity_for`."""
    return activity + timedelta(days=s.payout_lag_days)


def activity_for(value_date: date, s: Settings) -> date:
    """Inverse of `settle_date`, used to place a bank line we cannot explain."""
    return value_date - timedelta(days=s.payout_lag_days)


@dataclass
class _Day:
    gross: int = 0
    fees: int = 0
    refunded: int = 0
    disputed: int = 0
    charges: list[str] = field(default_factory=list)
    refunds: list[str] = field(default_factory=list)
    disputes: list[str] = field(default_factory=list)


def expected_payouts(ledger: Ledger, s: Settings) -> list[ExpectedPayout]:
    """One payout per (currency, payout day), using the fees the processor actually took.

    A day whose refunds and disputes outweigh its sales expects a debit (a negative payout).
    A day that nets to exactly zero has nothing to pay out, so it expects no bank line.
    """
    days: dict[tuple[str, date], _Day] = defaultdict(_Day)
    for c in ledger.charges:
        if c.succeeded:
            d = days[(c.currency, activity_date(c.created, s))]
            d.gross += c.amount
            d.fees += c.fee
            d.charges.append(c.charge_id)
    for r in ledger.refunds:
        d = days[(r.currency, activity_date(r.created, s))]
        d.refunded += r.amount  # fees are not returned on a refund
        d.refunds.append(r.refund_id)
    for x in ledger.disputes:
        d = days[(x.currency, activity_date(x.created, s))]
        d.disputed += x.amount + x.fee
        d.disputes.append(x.dispute_id)
    payouts = [
        ExpectedPayout(
            currency=currency,
            activity_date=when,
            value_date=settle_date(when, s),
            amount=d.gross - d.fees - d.refunded - d.disputed,
            gross=d.gross,
            fees=d.fees,
            refunded=d.refunded,
            disputed=d.disputed,
            charges=tuple(d.charges),
            refunds=tuple(d.refunds),
            disputes=tuple(d.disputes),
        )
        for (currency, when), d in sorted(days.items())
    ]
    return [p for p in payouts if p.amount != 0]


def match_payouts(
    expected: Iterable[ExpectedPayout], bank: Iterable[BankLine], s: Settings
) -> list[PayoutMatch]:
    """Pair expected payouts with bank lines that share a currency and value date."""
    payouts: dict[tuple[str, date], list[ExpectedPayout]] = defaultdict(list)
    for p in expected:
        payouts[(p.currency, p.value_date)].append(p)
    lines: dict[tuple[str, date], list[BankLine]] = defaultdict(list)
    for b in bank:
        lines[(b.currency, b.value_date)].append(b)
    matches = [
        m
        for key in sorted(payouts.keys() | lines.keys())
        for m in _match(payouts[key], lines[key], s)
    ]
    return sorted(matches, key=lambda m: (m.currency, m.activity_date, m.references))


def _match(payouts: list[ExpectedPayout], lines: list[BankLine], s: Settings) -> list[PayoutMatch]:
    open_payouts = list(payouts)
    open_lines = [b for b in lines if b.occurrence == 1]
    out = []
    # 1. Exact amounts first.
    for p in payouts:
        line = next((b for b in open_lines if b.amount == p.amount), None)
        if line is not None:
            open_payouts.remove(p)
            open_lines.remove(line)
            out.append(_pair(p, line, "matched"))
    # 2. What is left on both sides is a payout that arrived with the wrong amount.
    for p, line in zip(open_payouts, open_lines, strict=False):
        out.append(_pair(p, line, "amount_mismatch"))
    paired = min(len(open_payouts), len(open_lines))
    out += [
        PayoutMatch(p.currency, p.activity_date, p.value_date, "missing", p.amount, None, payout=p)
        for p in open_payouts[paired:]
    ]
    out += [
        PayoutMatch(
            b.currency,
            activity_for(b.value_date, s),
            b.value_date,
            "unexpected",
            None,
            b.amount,
            references=(b.reference,),
        )
        for b in open_lines[paired:]
    ]
    # 3. An exact repeat of a line (same date, reference and amount) is a duplicate of it.
    for repeat in (b for b in lines if b.occurrence > 1):
        for i, m in enumerate(out):
            if repeat.reference in m.references and m.bank_amount == repeat.amount:
                out[i] = replace(
                    m, duplicate_references=(*m.duplicate_references, repeat.reference)
                )
                break
    return out


def _pair(p: ExpectedPayout, line: BankLine, status: str) -> PayoutMatch:
    return PayoutMatch(
        currency=p.currency,
        activity_date=p.activity_date,
        value_date=p.value_date,
        status=status,
        expected=p.amount,
        bank_amount=line.amount,
        references=(line.reference,),
        payout=p,
    )


def payout_findings(matches: Iterable[PayoutMatch], s: Settings) -> list[Finding]:
    found = []
    for m in matches:
        cur = m.currency
        if m.status == "missing" and m.expected is not None and m.expected < 0:
            found.append(
                new_finding(
                    "debit_missing",
                    m.key,
                    cur,
                    -m.expected,
                    [
                        _expected_line(m, s),
                        f"Refunds and disputes outweighed sales, so the processor should have "
                        f"taken {fmt(-m.expected, cur, s)} back from the bank on "
                        f"{day(m.value_date)}. The statement has no {cur} debit that day.",
                    ],
                    _activity_refs(m),
                    label=f"{cur} debit for {day(m.activity_date)}",
                )
            )
        elif m.status == "missing" and m.expected is not None:
            found.append(
                new_finding(
                    "payout_missing",
                    m.key,
                    cur,
                    m.expected,
                    [
                        _expected_line(m, s),
                        f"The bank statement has no {cur} line dated {day(m.value_date)}.",
                    ],
                    _activity_refs(m),
                    label=f"{cur} payout for {day(m.activity_date)}",
                )
            )
        elif m.status == "amount_mismatch" and m.expected is not None:
            short = m.difference < 0
            found.append(
                new_finding(
                    "payout_amount_mismatch",
                    m.key,
                    cur,
                    abs(m.difference),
                    [
                        _expected_line(m, s),
                        f"The bank received {fmt(m.bank_amount or 0, cur, s)} "
                        f"({', '.join(m.references)}) on {day(m.value_date)}: "
                        f"{fmt(abs(m.difference), cur, s)} {'short' if short else 'too much'}.",
                    ],
                    [*m.references, *_activity_refs(m)],
                    category="payout_not_received" if short else "unidentified_funds",
                    label=f"{cur} payout for {day(m.activity_date)}",
                )
            )
        elif m.status == "unexpected":
            for ref in m.references:
                found.append(
                    new_finding(
                        "unexpected_bank_line",
                        ref,
                        cur,
                        m.bank_amount or 0,
                        [
                            f"Bank line {ref} for {fmt(m.bank_amount or 0, cur, s)} on "
                            f"{day(m.value_date)}: there is no {cur} processor activity on "
                            f"{day(m.activity_date)} to explain it."
                        ],
                        [ref],
                        label=f"Bank line {ref} on {day(m.value_date)}",
                    )
                )
        for ref in dict.fromkeys(m.duplicate_references):
            copies = 1 + m.duplicate_references.count(ref)
            times = "twice" if copies == 2 else f"{copies} times"
            evidence = [
                f"Reference {ref} for {fmt(m.bank_amount or 0, cur, s)} appears {times} "
                f"on the statement for {day(m.value_date)}."
            ]
            if m.status == "matched":
                evidence.append(
                    f"Only one {cur} payout was due that day (activity on "
                    f"{day(m.activity_date)}), and the first line matches it to the cent."
                )
            found.append(
                new_finding(
                    "duplicate_bank_line",
                    ref,
                    cur,
                    m.bank_amount or 0,
                    evidence,
                    [ref],
                    label=f"Bank line {ref} on {day(m.value_date)}",
                )
            )
    return found


def explain_gaps(
    findings: Iterable[Finding],
    matches: Iterable[PayoutMatch],
    orders: Iterable[Order],
    s: Settings,
) -> tuple[list[Finding], list[PayoutMatch]]:
    """Use the bank to settle what the events alone cannot.

    1. A payout short by exactly the amount of a refund that the books record but no
       webhook reported, on that refund's day: the refund happened, its event was lost.
       Only an unambiguous single candidate counts.
    2. A paid order with no payment: if that day's payout matches the bank without it,
       say so, because it proves no money arrived for the order.
    """
    findings, matches = list(findings), list(matches)
    orders_by_id = {o.order_id: o for o in orders}

    def order_day(f: Finding) -> date | None:
        o = orders_by_id.get(f.order_id or "")
        return activity_date(o.updated_at, s) if o else None

    for i, m in enumerate(matches):
        if m.status != "amount_mismatch" or m.difference >= 0:
            continue
        candidates = [
            j
            for j, f in enumerate(findings)
            if f.type == "refund_not_at_processor"
            and f.currency == m.currency
            and f.amount == -m.difference
            and order_day(f) == m.activity_date
        ]
        if len(candidates) != 1:
            continue
        j = candidates[0]
        f = findings[j]
        explained = replace(
            f,
            type="refund_event_missing",
            exposure=(Exposure(f.currency, "book_correction", f.amount),),
            evidence=(
                *f.evidence,
                f"The {m.currency} payout for {day(m.activity_date)} reached the bank "
                f"({', '.join(m.references)}, {day(m.value_date)}) "
                f"{fmt(-m.difference, m.currency, s)} short of the processor activity we "
                "hold: exactly this refund. So the refund did go out; only its notification "
                "is missing.",
            ),
            refs=(*f.refs, *m.references),
            related=(*f.related, m.key),
        )
        findings[j] = explained
        matches[i] = replace(m, status="explained", explained_by=explained.id)

    for j, f in enumerate(findings):
        if f.type != "paid_without_payment":
            continue
        tied = next(
            (
                m
                for m in matches
                if m.status == "matched"
                and m.currency == f.currency
                and m.activity_date == order_day(f)
            ),
            None,
        )
        if tied is not None:
            findings[j] = replace(
                f,
                evidence=(
                    *f.evidence,
                    f"The {tied.currency} payout for {day(tied.activity_date)} matches the bank "
                    f"to the cent ({', '.join(tied.references)}) without this order, so no "
                    "money arrived for it.",
                ),
                related=(*f.related, tied.key),
            )
    return findings, matches


def _expected_line(m: PayoutMatch, s: Settings) -> str:
    p, cur = m.payout, m.currency
    if p is None:
        return ""
    parts = []
    if p.charges:
        parts += [
            f"{count(len(p.charges), 'charge')} for {fmt(p.gross, cur, s)}",
            f"minus {fmt(p.fees, cur, s)} in fees",
        ]
    if p.refunds:
        parts.append(f"minus {count(len(p.refunds), 'refund')} for {fmt(p.refunded, cur, s)}")
    if p.disputes:
        parts.append(
            f"minus {count(len(p.disputes), 'dispute')} for {fmt(p.disputed, cur, s)} "
            "including dispute fees"
        )
    return (
        f"Expected {fmt(p.amount, cur, s)} on {day(p.value_date)} for {cur} activity on "
        f"{day(p.activity_date)} (UTC): {', '.join(parts)}."
    )


def _activity_refs(m: PayoutMatch) -> list[str]:
    p = m.payout
    return [*p.charges, *p.refunds, *p.disputes] if p else []
