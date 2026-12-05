from dataclasses import replace
from datetime import date

from recon.checks import find_order_discrepancies
from recon.config import DEFAULT_SETTINGS as S
from recon.ledger import build_ledger
from recon.model import Exposure
from recon.payouts import (
    activity_date,
    expected_payouts,
    explain_gaps,
    match_payouts,
    payout_findings,
    settle_date,
)
from tests.factories import bank_line, charge, dispute, order, refund, utc

# --- which day, which amount -----------------------------------------------------------------


def test_activity_day_is_the_utc_day_not_the_dublin_day():
    # 23:44 UTC on 1 April is already 2 April in Dublin (UTC+1 after 29 March).
    assert activity_date(utc("2026-04-01 23:44"), S) == date(2026, 4, 1)


def test_payout_reaches_the_bank_two_calendar_days_later_even_on_a_weekend():
    assert settle_date(date(2026, 3, 27), S) == date(2026, 3, 29)  # Friday -> Sunday


def test_payout_lag_comes_from_settings():
    assert settle_date(date(2026, 3, 27), replace(S, payout_lag_days=3)) == date(2026, 3, 30)


def test_expected_payout_nets_fees_refunds_and_disputes():
    ledger = build_ledger(
        [
            charge("e1", "ch_1", amount=10000, fee=175, at="2026-03-23 09:00"),
            charge("e2", "ch_2", pi="pi_2", amount=5000, fee=100, at="2026-03-23 10:00"),
            charge("e3", "ch_3", pi="pi_3", succeeded=False, at="2026-03-23 11:00"),
            refund("e4", "re_1", amount=3000, at="2026-03-23 12:00"),
            dispute("e5", "dp_1", amount=2000, fee=1500, at="2026-03-23 13:00"),
        ]
    )
    (p,) = expected_payouts(ledger, S)
    assert (p.currency, p.activity_date, p.value_date) == (
        "EUR",
        date(2026, 3, 23),
        date(2026, 3, 25),
    )
    assert p.amount == 15000 - 275 - 3000 - 3500
    assert (p.charges, p.refunds, p.disputes) == (("ch_1", "ch_2"), ("re_1",), ("dp_1",))


def test_refund_counts_on_its_own_day_and_only_its_own_amount():
    ledger = build_ledger(
        [
            charge(amount=10000, fee=175, at="2026-03-23 09:00"),
            refund(amount=3000, at="2026-03-24 09:00"),
        ]
    )
    by_day = {p.activity_date: p.amount for p in expected_payouts(ledger, S)}
    assert by_day == {date(2026, 3, 23): 9825, date(2026, 3, 24): -3000}


# --- matching the bank -----------------------------------------------------------------------


def _one_day(amount=10000, fee=175):
    return expected_payouts(
        build_ledger([charge(amount=amount, fee=fee, at="2026-03-23 09:00")]), S
    )


def test_exact_amount_matches():
    (m,) = match_payouts(_one_day(), [bank_line("2026-03-25", 9825)], S)
    assert (m.status, m.references, m.difference) == ("matched", ("TRF1",), 0)


def test_no_bank_line_means_missing():
    (m,) = match_payouts(_one_day(), [], S)
    assert (m.status, m.bank_amount) == ("missing", None)


def test_wrong_amount_is_a_mismatch():
    (m,) = match_payouts(_one_day(), [bank_line("2026-03-25", 9000)], S)
    assert (m.status, m.difference) == ("amount_mismatch", -825)


def test_other_currency_or_day_does_not_match():
    lines = [
        bank_line("2026-03-25", 9825, currency="GBP"),
        bank_line("2026-03-26", 9825, reference="TRF2"),
    ]
    statuses = sorted((m.status, m.currency) for m in match_payouts(_one_day(), lines, S))
    assert statuses == [("missing", "EUR"), ("unexpected", "EUR"), ("unexpected", "GBP")]


def test_repeated_bank_line_stays_matched_and_is_flagged():
    lines = [bank_line("2026-03-25", 9825), bank_line("2026-03-25", 9825, occurrence=2)]
    (m,) = match_payouts(_one_day(), lines, S)
    assert (m.status, m.duplicate_references) == ("matched", ("TRF1",))
    (f,) = payout_findings([m], S)
    assert (f.id, f.amount) == ("duplicate_bank_line:TRF1", 9825)
    assert f.exposure == (Exposure("EUR", "unidentified_funds", 9825),)


def test_two_payouts_on_one_value_date_pair_by_amount():
    # Happens if the lag rule changes (e.g. weekend payouts roll to Monday).
    ledger = build_ledger(
        [
            charge("e1", "ch_1", amount=10000, fee=175, at="2026-03-23 09:00"),
            charge("e2", "ch_2", pi="pi_2", amount=20000, fee=325, at="2026-03-24 09:00"),
        ]
    )
    lines = [bank_line("2026-03-26", 19675, reference="TRF2"), bank_line("2026-03-26", 9825)]
    expected = [replace(p, value_date=date(2026, 3, 26)) for p in expected_payouts(ledger, S)]
    assert sorted(m.status for m in match_payouts(expected, lines, S)) == ["matched", "matched"]


def test_payout_findings_for_missing_mismatch_and_unexpected():
    matches = match_payouts(_one_day(), [bank_line("2026-03-26", 500, reference="TRF9")], S)
    found = {f.id: f for f in payout_findings(matches, S)}
    assert set(found) == {"payout_missing:EUR:2026-03-23", "unexpected_bank_line:TRF9"}
    assert found["payout_missing:EUR:2026-03-23"].exposure == (
        Exposure("EUR", "payout_not_received", 9825),
    )
    assert "ch_1" in found["payout_missing:EUR:2026-03-23"].refs


def test_unexplained_short_payout_is_reported():
    matches = match_payouts(_one_day(), [bank_line("2026-03-25", 9000)], S)
    (f,) = payout_findings(matches, S)
    assert (f.id, f.amount) == ("payout_amount_mismatch:EUR:2026-03-23", 825)


# --- explaining a short payout with a refund the webhooks never told us about -----------------


def _refund_gap(bank_amount=9675, refund_day="2026-03-24 09:00", other_orders=()):
    """ORD-1 is refunded in the books on 24 March but no refund webhook arrived.
    ORD-2's charge makes up the 24 March payout of 196.75; the bank received less."""
    orders = [
        order("ORD-1", status="refunded", refunded=10000, updated=refund_day),
        order("ORD-2", amount=20000, payment_ref="pi_2", created="2026-03-24 09:00"),
        *other_orders,
    ]
    ledger = build_ledger(
        [
            charge("e1", "ch_1", amount=10000, fee=175, at="2026-03-23 10:01"),
            charge(
                "e2",
                "ch_2",
                pi="pi_2",
                order_id="ORD-2",
                amount=20000,
                fee=325,
                at="2026-03-24 09:01",
            ),
        ]
    )
    findings = find_order_discrepancies(orders, ledger, S)
    lines = [bank_line("2026-03-25", 9825), bank_line("2026-03-26", bank_amount, reference="TRF2")]
    matches = match_payouts(expected_payouts(ledger, S), lines, S)
    return explain_gaps(findings, matches, orders, S)


def test_short_payout_equal_to_an_unrecorded_refund_explains_both():
    findings, matches = _refund_gap()
    (f,) = [f for f in findings if f.order_id == "ORD-1"]
    assert f.id == "refund_event_missing:ORD-1"
    assert f.exposure == (Exposure("EUR", "book_correction", 10000),)
    assert "TRF2" in f.refs
    m = next(m for m in matches if m.activity_date == date(2026, 3, 24))
    assert (m.status, m.explained_by) == ("explained", "refund_event_missing:ORD-1")
    assert payout_findings(matches, S) == []


def test_gap_of_a_different_amount_is_not_explained():
    findings, matches = _refund_gap(bank_amount=9676)
    assert "refund_not_at_processor:ORD-1" in {f.id for f in findings}
    assert [f.type for f in payout_findings(matches, S)] == ["payout_amount_mismatch"]


def test_refund_recorded_on_another_day_does_not_explain_the_gap():
    findings, _ = _refund_gap(refund_day="2026-03-25 09:00")
    assert "refund_not_at_processor:ORD-1" in {f.id for f in findings}


def test_two_candidate_refunds_are_ambiguous_and_explain_nothing():
    twin = order(
        "ORD-3", status="refunded", refunded=10000, payment_ref="pi_3", updated="2026-03-24 09:00"
    )
    findings, matches = _refund_gap(other_orders=[twin])
    assert {"refund_not_at_processor:ORD-1", "refund_not_at_processor:ORD-3"} <= {
        f.id for f in findings
    }
    assert all(m.status != "explained" for m in matches)


def test_paid_order_without_payment_is_confirmed_by_a_matching_payout():
    orders = [
        order("ORD-1", payment_ref="pi_lost", updated="2026-03-23 12:00"),
        order("ORD-2", payment_ref="pi_1"),
    ]
    ledger = build_ledger([charge(order_id="ORD-2", amount=10000, fee=175, at="2026-03-23 10:01")])
    findings = find_order_discrepancies(orders, ledger, S)
    matches = match_payouts(expected_payouts(ledger, S), [bank_line("2026-03-25", 9825)], S)
    findings, _ = explain_gaps(findings, matches, orders, S)
    (f,) = findings
    assert f.id == "paid_without_payment:ORD-1"
    assert any("matches the bank" in line for line in f.evidence)


# --- wording the finance lead reads ----------------------------------------------------------


def test_expected_payout_is_explained_in_words():
    (f,) = payout_findings(match_payouts(_one_day(), [], S), S)
    assert f.evidence[0] == (
        "Expected EUR 98.25 on 25 Mar 2026 for EUR activity on 23 Mar 2026 (UTC): "
        "1 charge for EUR 100.00, minus EUR 1.75 in fees."
    )


def test_a_repeated_bank_line_is_said_to_appear_twice():
    lines = [bank_line("2026-03-25", 9825), bank_line("2026-03-25", 9825, occurrence=2)]
    (f,) = payout_findings(match_payouts(_one_day(), lines, S), S)
    assert "appears twice" in f.evidence[0]


# --- days when refunds outweigh sales ---------------------------------------------------------


def _refund_only_day():
    """A charge on 23 March is refunded on 27 March, a day with no other EUR activity."""
    return build_ledger(
        [
            charge("e1", "ch_1", amount=10000, fee=175, at="2026-03-23 09:00"),
            refund("e2", "re_1", amount=3000, at="2026-03-27 09:00"),
        ]
    )


def test_a_day_of_refunds_only_expects_a_debit():
    (debit,) = [p for p in expected_payouts(_refund_only_day(), S) if p.amount < 0]
    assert (debit.activity_date, debit.value_date, debit.amount) == (
        date(2026, 3, 27),
        date(2026, 3, 29),
        -3000,
    )


def test_a_missing_debit_is_not_reported_as_a_missing_payout():
    bank = [bank_line("2026-03-25", 9825)]  # the 23 March payout arrived; no debit on 29 March
    matches = match_payouts(expected_payouts(_refund_only_day(), S), bank, S)
    (f,) = payout_findings(matches, S)
    assert (f.id, f.amount) == ("debit_missing:EUR:2026-03-27", 3000)
    assert f.exposure == (Exposure("EUR", "book_correction", 3000),)


def test_a_day_that_nets_to_zero_expects_no_payout():
    ledger = build_ledger(
        [
            charge("e1", "ch_1", amount=10000, fee=175, at="2026-03-23 09:00"),
            charge("e2", "ch_2", pi="pi_2", amount=5000, fee=100, at="2026-03-24 09:00"),
            refund("e3", "re_1", amount=4900, at="2026-03-24 10:00"),
        ]
    )
    assert [p.activity_date for p in expected_payouts(ledger, S)] == [date(2026, 3, 23)]
