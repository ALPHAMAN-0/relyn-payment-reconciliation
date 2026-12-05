"""End-to-end check on the three real exports.

Every number here was verified by hand against the raw rows. The suite fails if the
service misses a discrepancy, invents one, or gets an amount wrong by a single cent.
"""

from collections import Counter

import pytest

from recon.config import DEFAULT_SETTINGS
from recon.parse import read_bank_lines, read_events, read_orders
from recon.reconcile import Report, reconcile

# finding id -> (currency, amount at stake in minor units)
EXPECTED_FINDINGS = {
    "payment_on_cancelled_order:ORD-100008": ("GBP", 5950),
    "payment_on_pending_order:ORD-100339": ("EUR", 7900),
    "paid_without_payment:ORD-100242": ("GBP", 7900),
    "paid_without_payment:ORD-100267": ("USD", 14900),
    "amount_mismatch:ORD-100124": ("USD", 4500),
    "currency_mismatch:ORD-100152": ("GBP", 8500),
    "duplicate_charge:ORD-100309": ("EUR", 5950),
    "unmatched_charge:ch_FnsEGycstR8zGhqYb0x4kqij": ("GBP", 7900),
    "refund_not_in_books:ORD-100102": ("EUR", 4000),
    "refund_not_in_books:ORD-100168": ("EUR", 6900),
    "refund_event_missing:ORD-100226": ("EUR", 15000),
    "dispute_opened:ORD-100241": ("EUR", 36400),
    "fee_above_contract:ch_pTD1bNzyygmA5vMqRLDlABwZ": ("EUR", 122),
    "fee_above_contract:ch_Snxc4Tp7Upzo1dpYKMeRjAmb": ("EUR", 180),
    "fee_above_contract:ch_llHVevNgFR7tlbMiSWcjDn8v": ("EUR", 698),
    "duplicate_bank_line:TRF0566107079": ("GBP", 49223),
    "payout_missing:USD:2026-04-02": ("USD", 68560),
}

EXPECTED_EXPOSURE = {
    "EUR": {
        "book_correction": 42300,
        "fee_recovery": 1000,
        "owed_to_customer": 5950,
        "under_dispute": 36400,
    },
    "GBP": {
        "book_correction": 8500,
        "not_collected": 7900,
        "owed_to_customer": 5950,
        "unidentified_funds": 57123,
    },
    "JPY": {},
    "USD": {
        "not_collected": 14900,
        "owed_to_customer": 4500,
        "payout_not_received": 68560,
    },
}

# Orders that look odd in the raw data but are fine. Reporting any of them is a false alarm.
CLEAN_ORDERS = {
    "ORD-100072": "refund webhook arrived 56 hours before its charge webhook",
    "ORD-100032": "two partial refunds arrived in reverse order (true total 50.00)",
    "ORD-100092": "order id in lower case in the event metadata",
    "ORD-100136": "order id with a trailing space in the event metadata",
    "ORD-100276": "order id with a trailing space in the event metadata",
    "ORD-100291": "order id in lower case in the event metadata",
    "ORD-100293": "lower-case order id; charged 23:44 UTC, which is the next day in Dublin",
    "ORD-100096": "charge webhook delivered twice",
    "ORD-100211": "JPY charge webhook delivered twice",
    "ORD-100292": "charge webhook delivered twice",
    "ORD-100219": "refund webhook delivered twice",
    "ORD-100040": "declined attempt, then a successful retry",
    "ORD-100165": "declined attempt, then a successful retry",
    "ORD-100332": "declined attempt, then a successful retry",
    "ORD-100001": "pending and never paid",
    "ORD-100414": "cancelled before payment, no payment reference",
    "ORD-100216": "JPY charge at 23:03 UTC, the next day in Dublin",
    "ORD-100351": "GBP charge at 23:50 UTC, the next day in Dublin",
}


@pytest.fixture(scope="module")
def report(data_dir) -> Report:
    s = DEFAULT_SETTINGS
    return reconcile(
        read_orders(data_dir / "orders.csv", s),
        read_events(data_dir / "stripe_events.jsonl"),
        read_bank_lines(data_dir / "bank_settlements.csv", s),
        s,
    )


def test_reports_exactly_the_known_discrepancies(report):
    found = {f.id: (f.currency, f.amount) for f in report.findings}
    assert found == EXPECTED_FINDINGS


def test_exposure_per_currency_and_category(report):
    assert report.exposure == EXPECTED_EXPOSURE


def test_payout_statuses(report):
    assert Counter(p.status for p in report.payouts) == {
        "matched": 48,
        "missing": 1,
        "explained": 1,
    }


def test_missing_usd_payout(report):
    payout = _payout(report, "USD", "2026-04-02")
    assert payout.status == "missing"
    assert payout.expected == 68560
    assert payout.references == ()


def test_eur_payout_short_by_exactly_the_unrecorded_refund(report):
    payout = _payout(report, "EUR", "2026-04-01")
    assert payout.status == "explained"
    assert (payout.expected, payout.bank_amount) == (155585, 140585)
    assert payout.explained_by == "refund_event_missing:ORD-100226"


def test_duplicate_bank_line_does_not_break_the_gbp_match(report):
    payout = _payout(report, "GBP", "2026-03-28")
    assert payout.status == "matched"
    assert payout.references == ("TRF0566107079",)
    assert payout.duplicate_references == ("TRF0566107079",)


@pytest.mark.parametrize(
    ("finding_id", "ref"),
    [
        ("refund_event_missing:ORD-100226", "TRF2658282020"),
        ("duplicate_charge:ORD-100309", "ch_MVYpR2AG17L6Jpnb37b0zBHV"),
        ("dispute_opened:ORD-100241", "dp_Hqk9peWbXVq0cvNHET5BU3Ye"),
        ("unmatched_charge:ch_FnsEGycstR8zGhqYb0x4kqij", "pi_x3cFwrQgSMnSXuArBkwWyMYu"),
        ("fee_above_contract:ch_pTD1bNzyygmA5vMqRLDlABwZ", "ORD-100093"),
        ("currency_mismatch:ORD-100152", "ORD-100152"),
    ],
)
def test_findings_carry_the_ids_needed_to_act(report, finding_id, ref):
    finding = next(f for f in report.findings if f.id == finding_id)
    assert ref in finding.refs


@pytest.mark.parametrize("order_id", sorted(CLEAN_ORDERS), ids=lambda o: f"{o}")
def test_clean_order_is_not_reported(report, order_id):
    assert [f.id for f in report.findings if order_id in f.refs] == [], CLEAN_ORDERS[order_id]


@pytest.mark.parametrize(
    ("currency", "day", "why"),
    [
        ("USD", "2026-03-24", "USD 241.48, same amount as 29 Mar but a different payout"),
        ("USD", "2026-03-29", "USD 241.48, same amount as 24 Mar but a different payout"),
        ("EUR", "2026-03-26", "lands in the bank on a Saturday"),
        ("GBP", "2026-03-27", "lands in the bank on a Sunday"),
        ("EUR", "2026-03-27", "includes two refunds, one received before its charge"),
        ("EUR", "2026-04-03", "includes the dispute and its fee"),
    ],
)
def test_clean_payout_matches(report, currency, day, why):
    assert _payout(report, currency, day).status == "matched", why


def _payout(report, currency, day):
    return next(
        p
        for p in report.payouts
        if p.currency == currency and p.activity_date.isoformat() == day
    )
