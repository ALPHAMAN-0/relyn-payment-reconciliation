"""The two outputs of a run: report.json for systems and REPORT.md for the finance lead.

Both come from a Report and nothing else, and neither records when it was run, so the same
data always gives byte-identical files. To change what a person reads, edit findings.py
(titles and actions) or the sentences in this file, never the generated files.
"""

import json
from collections import Counter
from collections.abc import Iterable
from datetime import date
from typing import Any

from recon.config import FeeRule, Settings
from recon.findings import CATEGORIES, RECORDS_ONLY, SEVERITIES, TYPES, day
from recon.model import Finding
from recon.money import fmt, number, to_major
from recon.payouts import PayoutMatch
from recon.reconcile import Report

TITLE = "Harbourline payment reconciliation"
NONE = "-"

# --- report.json -----------------------------------------------------------------------------


def money(minor: int, currency: str, s: Settings) -> dict[str, Any]:
    """Exact decimal text, plus the integer in minor units for arithmetic. Never a float."""
    return {"amount": to_major(minor, currency, s), "amount_minor": minor}


def finding_to_dict(f: Finding, s: Settings) -> dict[str, Any]:
    spec = TYPES[f.type]
    return {
        "id": f.id,
        "type": f.type,
        "title": spec.title,
        "severity": spec.severity,
        "label": f.label,
        "order_id": f.order_id,
        "ids": list(f.refs),
        "currency": f.currency,
        **money(f.amount, f.currency, s),
        "exposure": [
            {"currency": e.currency, "category": e.category, **money(e.amount, e.currency, s)}
            for e in f.exposure
        ],
        "evidence": list(f.evidence),
        "first_step": spec.todo,
        "recommended_action": spec.action,
        "related": list(f.related),
    }


def payout_to_dict(m: PayoutMatch, s: Settings) -> dict[str, Any]:
    cur, p = m.currency, m.payout
    both = m.expected is not None and m.bank_amount is not None
    breakdown = None
    if p is not None:
        breakdown = {
            "charges": len(p.charges),
            "gross": money(p.gross, cur, s),
            "fees": money(p.fees, cur, s),
            "refunds": money(p.refunded, cur, s),
            "disputes": money(p.disputed, cur, s),
            "ids": [*p.charges, *p.refunds, *p.disputes],
        }
    return {
        "currency": cur,
        "activity_date": m.activity_date.isoformat(),
        "value_date": m.value_date.isoformat(),
        "status": m.status,
        "expected": None if m.expected is None else money(m.expected, cur, s),
        "received": None if m.bank_amount is None else money(m.bank_amount, cur, s),
        "difference": money(m.difference, cur, s) if both else None,
        "bank_references": list(m.references),
        "duplicate_references": list(m.duplicate_references),
        "explained_by": m.explained_by,
        "breakdown": breakdown,
    }


def exposure_to_dict(r: Report, s: Settings) -> dict[str, Any]:
    return {
        cur: {
            "total": money(r.total(cur), cur, s),
            "cash_at_risk": money(r.cash_at_risk(cur), cur, s),
            "by_category": {cat: money(v, cur, s) for cat, v in per_category.items()},
        }
        for cur, per_category in r.exposure.items()
    }


def checks_to_dict(r: Report, s: Settings) -> dict[str, Any]:
    c = r.checks
    half, agree = c["half_cent_fees"]
    return {
        "retried_payments": c["retried_payments"],
        "cleaned_order_ids": c["cleaned_order_ids"],
        "late_evening_payments": c["late_evening_payments"],
        "half_cent_fees": {"charges": half, "processor_fee_agrees": agree},
        "same_amount_payouts": [
            {"currency": cur, **money(amount, cur, s), "activity_dates": list(days)}
            for cur, amount, days in c["same_amount_payouts"]
        ],
        "multi_part_refunds": c["multi_part_refunds"],
        "weekend_payouts": c["weekend_payouts"],
        "unpaid_orders": c["unpaid_orders"],
    }


def to_json(r: Report, s: Settings) -> str:
    severity = Counter(TYPES[f.type].severity for f in r.findings)
    period = r.period
    body = {
        "period": None
        if period is None
        else {"from": period[0].isoformat(), "to": period[1].isoformat()},
        "inputs": r.counts,
        "summary": {
            "discrepancies": len(r.findings),
            "by_severity": {sev: severity[sev] for sev in SEVERITIES},
            "payouts": dict(Counter(m.status for m in r.payouts)),
            "exposure": exposure_to_dict(r, s),
        },
        "discrepancies": [finding_to_dict(f, s) for f in r.findings],
        "payouts": [payout_to_dict(m, s) for m in r.payouts],
        "checked_and_fine": checks_to_dict(r, s),
    }
    return json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# --- REPORT.md -------------------------------------------------------------------------------


def to_markdown(r: Report, s: Settings) -> str:
    sections = [
        _header(r),
        _short_version(r, s),
        _do_first(r, s),
        _money_table(r, s),
        _every_discrepancy(r, s),
        _checked_and_fine(r, s),
        _method(s),
        _payout_appendix(r, s),
    ]
    return "\n\n".join("\n".join(lines) for lines in sections) + "\n"


def _header(r: Report) -> list[str]:
    n = r.counts
    span = f", {day(r.period[0])} to {day(r.period[1])}" if r.period else ""
    return [
        f"# {TITLE}{span}",
        "",
        f"This report compares three exports: the orders export ({n['orders']} orders), the "
        f"payment processor's notifications ({n['processor_events']} distinct events) and the "
        f"bank statement ({n['bank_lines']} lines). Amounts stay in their own currency; nothing "
        "is converted. All times are UTC.",
    ]


def _short_version(r: Report, s: Settings) -> list[str]:
    affected = [cur for cur, per_category in r.exposure.items() if per_category]
    clean = [cur for cur, per_category in r.exposure.items() if not per_category]
    out = ["## The short version", ""]
    if not r.findings:
        out.append("- **Nothing to fix.** Every order, payment and payout reconciles.")
    else:
        line = (
            f"- **{_count(len(r.findings), 'discrepancy', 'discrepancies')}** to deal with, "
            f"in {_and(affected)}."
        )
        if clean:
            line += f" Nothing is wrong in {_and(clean)}."
        out.append(line)
        totals = [fmt(r.total(cur), cur, s) for cur in affected]
        out.append(f"- **Money involved:** {_and(totals)}.")
        cash = [fmt(r.cash_at_risk(cur), cur, s) for cur in affected if r.cash_at_risk(cur)]
        records = [
            fmt(r.total(cur) - r.cash_at_risk(cur), cur, s)
            for cur in affected
            if r.total(cur) != r.cash_at_risk(cur)
        ]
        if cash:
            out.append(
                f"- **Cash at risk:** {_and(cash)}. This money is owed, missing or still "
                "to recover."
            )
        if records:
            out.append(
                f"- **Records to correct:** {_and(records)}. Here the cash is right and only "
                "the records are wrong."
            )
    due = [m for m in r.payouts if m.expected is not None]
    matched = sum(1 for m in due if m.status == "matched")
    out.append(
        f"- **Payouts:** {matched} of {len(due)} daily payouts reached the bank to the cent."
    )
    by_id = {f.id: f for f in r.findings}
    for m in r.payouts:
        problem = _payout_problem(m, by_id, s)
        if problem:
            out.append(f"  - {problem}")
    return out


def _payout_problem(m: PayoutMatch, by_id: dict[str, Finding], s: Settings) -> str:
    cur, parts = m.currency, []
    if m.status == "missing" and m.expected is not None:
        parts.append(
            f"The {cur} payout of {fmt(m.expected, cur, s)} for {day(m.activity_date)} never "
            f"reached the bank. It was due on {day(m.value_date)}."
        )
    elif m.status == "explained":
        f = by_id.get(m.explained_by or "")
        if f is not None and f.type == "refund_event_missing":
            reason = (
                f"exactly the refund on {_lower_first(f.label)}, which our system was never "
                "told about"
            )
        else:
            reason = f"explained by {f.label if f else m.explained_by}"
        parts.append(
            f"The {cur} payout for {day(m.activity_date)} arrived "
            f"{fmt(-m.difference, cur, s)} short. The gap is {reason}."
        )
    elif m.status == "amount_mismatch":
        direction = "short" if m.difference < 0 else "more than expected"
        parts.append(
            f"The {cur} payout for {day(m.activity_date)} arrived "
            f"{fmt(abs(m.difference), cur, s)} {direction}, and nothing in the data explains it."
        )
    elif m.status == "unexpected":
        parts.append(
            f"The bank received {fmt(m.bank_amount or 0, cur, s)} "
            f"({', '.join(m.references)}) on {day(m.value_date)}, which matches no payout."
        )
    for ref in dict.fromkeys(m.duplicate_references):
        copies = 1 + m.duplicate_references.count(ref)
        times = "twice" if copies == 2 else f"{copies} times"
        parts.append(
            f"Bank transfer {ref} ({fmt(m.bank_amount or 0, cur, s)}) is listed {times} on the "
            f"statement for {day(m.value_date)}."
        )
    return " ".join(parts)


def _do_first(r: Report, s: Settings) -> list[str]:
    urgent = [f for f in r.findings if TYPES[f.type].severity == "high"]
    out = ["## Do these first", ""]
    if not urgent:
        out.append("Nothing is urgent. Work through the items below in order.")
        return out
    out += [
        f"The {len(urgent)} high-priority items, most urgent first. The evidence for each is "
        'under "Every discrepancy".',
        "",
        "| # | Item | Amount | First step |",
        "|---:|---|---:|---|",
    ]
    for i, f in enumerate(urgent, 1):
        spec = TYPES[f.type]
        item = f"{f.label}: {_lower_first(spec.title)}"
        out.append(f"| {i} | {item} | {fmt(f.amount, f.currency, s)} | {spec.todo} |")
    rest = len(r.findings) - len(urgent)
    if rest:
        out += ["", f"Then work through the other {_count(rest, 'item')} below, in order."]
    return out


def _money_table(r: Report, s: Settings) -> list[str]:
    out = ["## Money involved, by currency", ""]
    currencies = list(r.exposure)
    if not currencies:
        out.append("No money was involved.")
        return out
    used = [cat for cat in CATEGORIES if any(cat in r.exposure[cur] for cur in currencies)]

    def row(name: str, cells: Iterable[str]) -> str:
        return f"| {name} | {' | '.join(cells)} |"

    def category_row(cat: str) -> str:
        amounts = [r.exposure[cur].get(cat, 0) for cur in currencies]
        return row(
            CATEGORIES[cat],
            [number(a, cur, s) if a else NONE for a, cur in zip(amounts, currencies, strict=True)],
        )

    out += [
        "Each column is in its own currency.",
        "",
        row("", currencies),
        "|---|" + "---:|" * len(currencies),
    ]
    out += [category_row(cat) for cat in used if cat not in RECORDS_ONLY]
    out.append(
        row("**Cash at risk**", [f"**{number(r.cash_at_risk(c), c, s)}**" for c in currencies])
    )
    out += [category_row(cat) for cat in used if cat in RECORDS_ONLY]
    out.append(row("**Total**", [f"**{number(r.total(c), c, s)}**" for c in currencies]))
    for f in r.findings:
        legs = sorted({e.currency for e in f.exposure})
        if len(legs) > 1:
            out += [
                "",
                f"{f.label} counts in both {_and(legs)}: {_lower_first(TYPES[f.type].title)}.",
            ]
    return out


def _every_discrepancy(r: Report, s: Settings) -> list[str]:
    out = ["## Every discrepancy", ""]
    if not r.findings:
        out.append("None.")
        return out
    out.append(
        "Grouped by kind, most urgent first. Each item lists its evidence and the IDs to look "
        "up. The finding ID is the same in report.json."
    )
    groups: dict[str, list[Finding]] = {}
    for f in r.findings:
        groups.setdefault(f.type, []).append(f)
    for n, (type_, items) in enumerate(groups.items(), 1):
        spec = TYPES[type_]
        total = _and(_per_currency(((f.currency, f.amount) for f in items), s))
        out += [
            "",
            f"### {n}. {spec.title}",
            "",
            f"Priority: {spec.severity}. {_count(len(items), 'item')}, {total}.",
            "",
            f"**What to do:** {spec.action}",
        ]
        for f in items:
            out += ["", f"**{f.label}**: {fmt(f.amount, f.currency, s)}", ""]
            out += [f"- {line}" for line in f.evidence]
            out.append(f"- IDs to look up: {', '.join(f'`{i}`' for i in f.refs)}")
            out.append(f"- Finding ID: `{f.id}`")
    return out


def _checked_and_fine(r: Report, s: Settings) -> list[str]:
    c = r.checks
    out = [
        "## Checked and fine",
        "",
        "These look wrong at first sight but are correct. Nothing needs doing.",
        "",
        "- **Repeated and late notifications.** The processor sometimes sends a notification "
        "twice, or after a later one. Each was counted once, in the processor's own time order.",
    ]
    if n := c["retried_payments"]:
        out.append(
            f"- **Retried payments.** {_count(n, 'order')} had a declined card followed by a "
            "successful retry. Each customer was charged once."
        )
    if n := c["cleaned_order_ids"]:
        out.append(
            f"- **Order numbers written differently.** {_count(n, 'processor notification')} "
            "give the order number in lower case or with a trailing space. They still match "
            "their orders."
        )
    if n := c["late_evening_payments"]:
        out.append(
            f"- **Payments just before midnight UTC.** {_count(n, 'payment')} were made between "
            "23:00 and midnight UTC, which is already the next day in Dublin. The processor "
            "counts them in that UTC day's payout, and so does this report."
        )
    half, agree = c["half_cent_fees"]
    if half:
        line = (
            f"- **Fees of exactly half a cent.** For {_count(half, 'payment')} the contracted "
            "fee comes to exactly half a cent. The processor rounds these up, and so does this "
            "report: "
        )
        if agree == half:
            line += "all of them agree to the cent."
        else:
            line += (
                f"{agree} agree to the cent, and the other {half - agree} are among the fee "
                "differences listed above."
            )
        out.append(line)
    for cur, amount, days in c["same_amount_payouts"]:
        out.append(
            f"- **Same amount on different days.** The bank received {fmt(amount, cur, s)} "
            f"for activity on {_and([day(date.fromisoformat(d)) for d in days])}. These are "
            "separate payouts that happen to be equal, not a duplicate."
        )
    if n := c["multi_part_refunds"]:
        out.append(
            f"- **Refunds in several parts.** {_count(n, 'order')} were refunded in more than "
            "one part. Every part counts, and together they match the refund in the books."
        )
    if n := c["weekend_payouts"]:
        out.append(
            f"- **Weekend payouts.** Payouts reach the bank {s.payout_lag_days} calendar days "
            f"after the activity, weekends included. {_count(n, 'payout')} landed on a "
            "Saturday or Sunday and matched."
        )
    if unpaid := c["unpaid_orders"]:
        counts = _and([f"{n} {status}" for status, n in unpaid.items()])
        out.append(
            f"- **Orders that took no money.** {counts} orders have no payment, as expected."
        )
    for cur, per_category in r.exposure.items():
        if not per_category:
            out.append(
                f"- **{cur}.** Every {cur} order, payment and payout reconciles. Nothing to do."
            )
    return out


def _method(s: Settings) -> list[str]:
    fees = _and([_fee_terms(cur, rule) for cur, rule in s.fees.items()])
    return [
        "## How this was checked",
        "",
        "1. Every order was compared with what the processor did for it: payments, refunds "
        "and disputes. Processor activity is linked to an order by its payment reference, or "
        "by the order number when the reference is missing.",
        "2. Every processor payment, refund and dispute was traced back to an order.",
        f"3. Every processor fee was checked against the contract ({fees}), rounded to the "
        "cent with half a cent rounding up.",
        f"4. Each payout was rebuilt for its currency and {s.payout_tz} day: payments, minus "
        "the fees actually taken, minus refunds, minus disputes and their fees. It should "
        f"reach the bank {s.payout_lag_days} calendar days later, and was compared with the "
        "bank statement to the cent.",
        "5. Amounts are counted in whole cents (whole yen for JPY), so nothing is lost to "
        "rounding along the way.",
        f"6. Order times in the export are {s.books_tz} local time and were converted to UTC. "
        "Processor times are already UTC.",
    ]


def _payout_appendix(r: Report, s: Settings) -> list[str]:
    out = [
        "## Appendix: every daily payout",
        "",
        "The activity day is the UTC day of the processor activity a payout covers; the bank "
        "date is when it should arrive.",
        "",
        "| Currency | Activity day | Bank date | Expected | Received | Bank reference | Result |",
        "|---|---|---|---:|---:|---|---|",
    ]
    by_id = {f.id: f for f in r.findings}
    for m in r.payouts:
        cur = m.currency
        cells = [
            cur,
            day(m.activity_date),
            day(m.value_date),
            NONE if m.expected is None else number(m.expected, cur, s),
            NONE if m.bank_amount is None else number(m.bank_amount, cur, s),
            ", ".join(m.references) or NONE,
            _result(m, by_id, s),
        ]
        out.append(f"| {' | '.join(cells)} |")
    return out


def _result(m: PayoutMatch, by_id: dict[str, Finding], s: Settings) -> str:
    cur = m.currency
    if m.status == "matched":
        return "Matched, but listed twice on the statement" if m.duplicate_references else "Matched"
    if m.status == "missing":
        return "**Missing**"
    if m.status == "explained":
        f = by_id.get(m.explained_by or "")
        cause = f.label if f else m.explained_by
        return f"Short by {number(-m.difference, cur, s)}, explained by {cause}"
    if m.status == "amount_mismatch":
        direction = "Short" if m.difference < 0 else "Over"
        return f"**{direction} by {number(abs(m.difference), cur, s)}**"
    return "**No processor activity behind it**"


# --- small helpers ---------------------------------------------------------------------------


def _fee_terms(currency: str, rule: FeeRule) -> str:
    """'EUR 1.5% + 0.25', or 'JPY 3.6%' when there is no fixed part."""
    return f"{currency} {rule.percent}%" + (f" + {rule.fixed}" if rule.fixed else "")


def _per_currency(amounts: Iterable[tuple[str, int]], s: Settings) -> list[str]:
    totals: dict[str, int] = {}
    for cur, amount in amounts:
        totals[cur] = totals.get(cur, 0) + amount
    return [fmt(v, cur, s) for cur, v in sorted(totals.items())]


def _and(items: list[str]) -> str:
    """['a', 'b', 'c'] -> 'a, b and c'."""
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _count(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]
