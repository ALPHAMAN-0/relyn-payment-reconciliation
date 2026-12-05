"""The two outputs: report.json (for systems) and REPORT.md (for the finance lead)."""

import json
import random
import time

import pytest

from recon.config import DEFAULT_SETTINGS as S
from recon.parse import read_bank_lines, read_events, read_orders
from recon.reconcile import reconcile
from recon.render import to_json, to_markdown
from tests.factories import bank_line, charge, order, refund


@pytest.fixture(scope="module")
def inputs(data_dir):
    return (
        read_orders(data_dir / "orders.csv", S),
        read_events(data_dir / "stripe_events.jsonl"),
        read_bank_lines(data_dir / "bank_settlements.csv", S),
    )


@pytest.fixture(scope="module")
def baseline(inputs):
    return to_json(reconcile(*inputs, S), S)


# --- idempotent and deterministic ------------------------------------------------------------


def test_same_input_gives_byte_identical_json(inputs, baseline):
    assert to_json(reconcile(*inputs, S), S) == baseline


def test_events_file_fed_twice_changes_nothing(inputs, baseline):
    orders, events, bank = inputs
    assert to_json(reconcile(orders, events + events, bank, S), S) == baseline


def test_orders_and_bank_fed_twice_change_nothing(inputs, baseline):
    orders, events, bank = inputs
    assert to_json(reconcile(orders + orders, events, bank + bank, S), S) == baseline


def test_arrival_order_of_events_does_not_matter(inputs, baseline):
    orders, events, bank = inputs
    shuffled = list(events)
    random.Random(42).shuffle(shuffled)
    assert to_json(reconcile(orders, shuffled, bank, S), S) == baseline


def test_machine_time_zone_does_not_matter(inputs, baseline, monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    try:
        assert to_json(reconcile(*inputs, S), S) == baseline
    finally:
        monkeypatch.undo()
        time.tzset()


# --- report.json -----------------------------------------------------------------------------


def test_json_never_contains_floats(baseline):
    def walk(node):
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        else:
            assert not isinstance(node, float), node

    walk(json.loads(baseline))


def test_each_discrepancy_has_what_the_brief_asks_for(baseline):
    for d in json.loads(baseline)["discrepancies"]:
        assert (
            d["type"] and d["ids"] and d["currency"] and d["evidence"] and d["recommended_action"]
        )
        assert isinstance(d["amount_minor"], int) and isinstance(d["amount"], str)


def test_amounts_are_exact_decimal_strings(baseline):
    missing = next(
        d
        for d in json.loads(baseline)["discrepancies"]
        if d["id"] == "payout_missing:USD:2026-04-02"
    )
    assert (missing["amount"], missing["amount_minor"], missing["currency"]) == (
        "685.60",
        68560,
        "USD",
    )


def test_exposure_totals_per_currency(baseline):
    exposure = json.loads(baseline)["summary"]["exposure"]
    assert {c: e["total"]["amount"] for c, e in exposure.items()} == {
        "EUR": "856.50",
        "GBP": "794.73",
        "JPY": "0",
        "USD": "879.60",
    }
    assert exposure["EUR"]["cash_at_risk"]["amount"] == "433.50"


def test_checked_and_fine_counts_come_from_the_data(inputs):
    checks = reconcile(*inputs, S).checks
    assert checks["retried_payments"] == 7
    assert checks["cleaned_order_ids"] == 5
    assert checks["late_evening_payments"] == 8
    assert checks["half_cent_fees"] == (243, 241)
    assert checks["same_amount_payouts"] == (("USD", 24148, ("2026-03-24", "2026-03-29")),)
    assert checks["unpaid_orders"] == {"cancelled": 8, "failed": 24, "pending": 11}


# --- REPORT.md -------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def markdown(inputs):
    return to_markdown(reconcile(*inputs, S), S)


def test_markdown_has_the_sections_a_finance_lead_needs(markdown):
    for heading in (
        "## The short version",
        "## Do these first",
        "## Money involved, by currency",
        "## Every discrepancy",
        "## Checked and fine",
        "## How this was checked",
        "## Appendix: every daily payout",
    ):
        assert heading in markdown


def test_markdown_states_totals_and_clean_currencies(markdown):
    for text in ("EUR 856.50", "GBP 794.73", "USD 879.60", "JPY"):
        assert text in markdown


def test_markdown_names_every_finding(inputs, markdown):
    for f in reconcile(*inputs, S).findings:
        assert f.key in markdown, f.id


def test_markdown_groups_findings_of_one_type_under_one_action(markdown):
    assert markdown.count("Processor fee above the contracted rate") == 1


def test_a_clean_run_says_so_in_plain_english():
    """One order refunded in two parts, every payout on the statement: nothing to fix."""
    orders = [order(status="partially_refunded", refunded=5000)]
    events = [
        charge(amount=10000, fee=175, at="2026-03-23 09:00"),
        refund("e2", "re_1", amount=2000, refunded_total=2000, at="2026-03-24 09:00"),
        refund("e3", "re_2", amount=3000, refunded_total=5000, at="2026-03-25 09:00"),
    ]
    bank = [
        bank_line("2026-03-25", 9825),
        bank_line("2026-03-26", -2000, reference="TRF2"),
        bank_line("2026-03-27", -3000, reference="TRF3"),
    ]
    report = reconcile(orders, events, bank, S)
    assert report.findings == ()
    md = to_markdown(report, S)
    assert "**Nothing to fix.**" in md
    assert "3 of 3 daily payouts reached the bank to the cent." in md
    assert "1 order received a refund in more than one part." in md
    assert "Nothing is urgent." in md
