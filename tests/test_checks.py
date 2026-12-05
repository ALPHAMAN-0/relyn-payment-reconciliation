"""Order <-> processor rules. Each rule has a case that fires and a look-alike that must not."""

from recon.checks import find_order_discrepancies
from recon.config import DEFAULT_SETTINGS as S
from recon.ledger import build_ledger
from recon.model import Exposure
from tests.factories import charge, dispute, order, refund


def findings(orders, events):
    return {f.id: f for f in find_order_discrepancies(orders, build_ledger(events), S)}


def test_clean_paid_order_has_no_findings():
    assert findings([order()], [charge()]) == {}


# --- status versus money -------------------------------------------------------------------


def test_cancelled_order_that_was_charged():
    found = findings([order(status="cancelled", updated="2026-03-23 10:16")], [charge()])
    f = found["payment_on_cancelled_order:ORD-1"]
    assert (f.currency, f.amount) == ("EUR", 10000)
    assert f.exposure == (Exposure("EUR", "owed_to_customer", 10000),)
    assert "ch_1" in f.refs


def test_cancelled_order_refunded_in_full_is_clean():
    events = [charge(), refund(amount=10000)]
    assert findings([order(status="cancelled", refunded=10000)], events) == {}


def test_cancelled_order_without_payment_is_clean():
    assert findings([order(status="cancelled", payment_ref=None)], []) == {}


def test_pending_order_that_was_charged():
    f = findings([order(status="pending")], [charge()])["payment_on_pending_order:ORD-1"]
    assert f.exposure == (Exposure("EUR", "book_correction", 10000),)


def test_pending_order_without_payment_is_clean():
    assert findings([order(status="pending")], []) == {}


def test_failed_order_that_was_charged():
    assert "payment_on_failed_order:ORD-1" in findings([order(status="failed")], [charge()])


def test_paid_order_whose_only_attempt_failed():
    f = findings([order()], [charge(succeeded=False)])["paid_without_payment:ORD-1"]
    assert f.exposure == (Exposure("EUR", "not_collected", 10000),)
    assert any("card_declined" in line for line in f.evidence)


def test_paid_order_with_no_events_at_all():
    f = findings([order()], [])["paid_without_payment:ORD-1"]
    assert any("No payment event" in line for line in f.evidence)


def test_declined_attempt_then_successful_retry_is_clean():
    events = [charge("evt_1", "ch_fail", succeeded=False), charge("evt_2", "ch_ok")]
    assert findings([order()], events) == {}


# --- amounts ---------------------------------------------------------------------------------


def test_two_successful_charges_for_one_order():
    events = [charge("evt_1", "ch_1", pi="pi_1"), charge("evt_2", "ch_2", pi="pi_dup")]
    f = findings([order()], events)["duplicate_charge:ORD-1"]
    assert (f.currency, f.amount) == ("EUR", 10000)
    assert {"ch_2", "pi_dup"} <= set(f.refs)


def test_customer_overcharged():
    f = findings([order(amount=24900, currency="USD")], [charge(amount=29400, currency="usd")])
    assert f["amount_mismatch:ORD-1"].exposure == (Exposure("USD", "owed_to_customer", 4500),)


def test_customer_undercharged():
    f = findings([order(amount=24900, currency="USD")], [charge(amount=20000, currency="usd")])
    assert f["amount_mismatch:ORD-1"].exposure == (Exposure("USD", "not_collected", 4900),)


def test_charged_in_another_currency_needs_both_books_corrected():
    found = findings([order(amount=8500, currency="GBP")], [charge(amount=8500, currency="eur")])
    f = found["currency_mismatch:ORD-1"]
    assert (f.currency, f.amount) == ("GBP", 8500)
    assert f.exposure == (
        Exposure("GBP", "book_correction", 8500),
        Exposure("EUR", "book_correction", 8500),
    )
    # The EUR fee is correct for an EUR charge, so it must not also show up as a fee finding.
    assert list(found) == ["currency_mismatch:ORD-1"]


# --- refunds and disputes --------------------------------------------------------------------


def test_refund_at_processor_missing_from_books():
    f = findings([order()], [charge(), refund(amount=4000)])["refund_not_in_books:ORD-1"]
    assert (f.amount, f.exposure) == (4000, (Exposure("EUR", "book_correction", 4000),))


def test_second_refund_missing_from_books():
    # ORD-100168: books stopped at the first partial refund; the processor refunded in full.
    events = [
        charge(amount=9900),
        refund("evt_r1", "re_1", amount=3000, refunded_total=3000, charge_amount=9900),
        refund("evt_r2", "re_2", amount=6900, refunded_total=9900, charge_amount=9900),
    ]
    books = order(amount=9900, status="partially_refunded", refunded=3000)
    assert findings([books], events)["refund_not_in_books:ORD-1"].amount == 6900


def test_refund_in_books_missing_at_processor():
    f = findings([order(status="refunded", refunded=10000)], [charge()])
    assert f["refund_not_at_processor:ORD-1"].exposure == (
        Exposure("EUR", "owed_to_customer", 10000),
    )


def test_matching_partial_refunds_are_clean():
    events = [
        charge(),
        refund("evt_r2", "re_2", amount=3000, refunded_total=5000, at="2026-03-25 03:55"),
        refund("evt_r1", "re_1", amount=2000, refunded_total=2000, at="2026-03-25 03:41"),
    ]
    assert findings([order(status="partially_refunded", refunded=5000)], events) == {}


def test_refund_notification_lost_between_two_we_hold():
    # The processor's running total says 80.00 was refunded but we only hold 20.00 + 30.00.
    events = [
        charge(),
        refund("evt_r1", "re_1", amount=2000, refunded_total=2000),
        refund("evt_r3", "re_3", amount=3000, refunded_total=8000, at="2026-03-26 12:00"),
    ]
    books = order(status="partially_refunded", refunded=8000)
    f = findings([books], events)["refund_events_incomplete:ch_1"]
    assert (f.amount, f.order_id) == (3000, "ORD-1")


def test_dispute_withdraws_amount_and_fee():
    f = findings([order(amount=34900)], [charge(amount=34900), dispute(amount=34900, fee=1500)])
    d = f["dispute_opened:ORD-1"]
    assert d.exposure == (Exposure("EUR", "under_dispute", 36400),)
    assert "dp_1" in d.refs


# --- fees and unmatched activity -------------------------------------------------------------


def test_fee_above_contract():
    f = findings([order(amount=49900)], [charge(amount=49900, fee=1472)])
    fee = f["fee_above_contract:ch_1"]
    assert (fee.amount, fee.order_id) == (698, "ORD-1")
    assert fee.exposure == (Exposure("EUR", "fee_recovery", 698),)


def test_fee_below_contract():
    assert "fee_below_contract:ch_1" in findings(
        [order(amount=49900)], [charge(amount=49900, fee=700)]
    )


def test_charge_without_any_order():
    f = findings([order()], [charge(pi="pi_x", order_id="ORD-512")])["unmatched_charge:ch_1"]
    assert f.exposure == (Exposure("EUR", "unidentified_funds", 10000),)
    assert {"pi_x", "ORD-512"} <= set(f.refs)


def test_failed_charge_without_order_moves_no_money():
    assert findings([], [charge(pi="pi_x", order_id="ORD-512", succeeded=False)]) == {}


def test_refund_and_dispute_without_any_order():
    found = findings([], [refund(pi="pi_x", order_id=None), dispute(pi="pi_x", order_id=None)])
    assert set(found) == {"unmatched_refund:re_1", "unmatched_dispute:dp_1"}


# --- wording the finance lead reads ----------------------------------------------------------


def test_fee_evidence_names_the_rate_actually_applied():
    found = findings([order(amount=49900)], [charge(amount=49900, fee=1472)])
    evidence = found["fee_above_contract:ch_1"].evidence
    assert any("2.9% + EUR 0.25" in line for line in evidence)


def test_order_statuses_are_written_as_words():
    found = findings([order(status="partially_refunded", refunded=2000)], [charge()])
    text = " ".join(found["refund_not_at_processor:ORD-1"].evidence)
    assert "'partially refunded'" in text
    assert "partially_refunded" not in text


# --- refunds that already returned money taken beyond the order -----------------------------
# A refund the books do not record is taken to return the extra charge first, then an
# overcharge; only what is left is a refund missing from the books.


def _charged_twice(*refunds):
    return [charge("evt_1", "ch_1", pi="pi_1"), charge("evt_2", "ch_2", pi="pi_dup"), *refunds]


def test_duplicate_charge_refunded_at_the_processor_is_clean():
    events = _charged_twice(refund("evt_3", "re_1", amount=10000, charge_id="ch_2", pi="pi_dup"))
    assert findings([order()], events) == {}


def test_duplicate_charge_partly_refunded_reports_what_is_still_owed():
    events = _charged_twice(refund("evt_3", "re_1", amount=4000, charge_id="ch_2", pi="pi_dup"))
    found = findings([order()], events)
    assert set(found) == {"duplicate_charge:ORD-1"}
    f = found["duplicate_charge:ORD-1"]
    assert f.exposure == (Exposure("EUR", "owed_to_customer", 6000),)
    assert any("already refunded EUR 40.00" in line for line in f.evidence)


def test_refund_beyond_the_extra_charge_is_still_missing_from_the_books():
    events = _charged_twice(
        refund("evt_3", "re_1", amount=10000, charge_id="ch_2", pi="pi_dup"),
        refund("evt_4", "re_2", amount=3000, charge_id="ch_1", at="2026-03-25 12:00"),
    )
    found = findings([order()], events)
    assert set(found) == {"refund_not_in_books:ORD-1"}
    assert found["refund_not_in_books:ORD-1"].amount == 3000


def test_overcharge_refunded_at_the_processor_is_clean():
    events = [
        charge(amount=29400, currency="usd"),
        refund(amount=4500, charge_amount=29400, currency="usd"),
    ]
    assert findings([order(amount=24900, currency="USD")], events) == {}


def test_cancelled_order_charged_twice_is_one_finding_for_both_charges():
    found = findings([order(status="cancelled")], _charged_twice())
    assert set(found) == {"payment_on_cancelled_order:ORD-1"}
    assert found["payment_on_cancelled_order:ORD-1"].amount == 20000


def test_cancelled_order_refunded_at_the_processor_but_not_in_the_books_is_clean():
    assert findings([order(status="cancelled")], [charge(), refund(amount=10000)]) == {}


def test_cancelled_order_the_books_call_refunded_but_the_processor_did_not_is_one_finding():
    found = findings([order(status="cancelled", refunded=10000)], [charge()])
    assert set(found) == {"payment_on_cancelled_order:ORD-1"}
    evidence = found["payment_on_cancelled_order:ORD-1"].evidence
    assert "The books record EUR 100.00 refunded." in evidence
