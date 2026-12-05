import pytest

from recon.ledger import build_ledger, link
from recon.parse import read_events
from tests.factories import charge, dispute, order, refund


def test_duplicate_webhook_deliveries_count_once():
    ledger = build_ledger([charge(), charge()])
    assert len(ledger.charges) == 1
    assert ledger.duplicates == 1


def test_refund_received_before_its_charge_is_kept():
    ledger = build_ledger([refund(at="2026-03-25 10:00"), charge(at="2026-03-23 10:00")])
    assert [r.refund_id for r in ledger.refunds] == ["re_1"]
    assert [c.charge_id for c in ledger.charges] == ["ch_1"]


def test_partial_refunds_received_in_reverse_add_up_by_refund_id():
    # ORD-100032: the later refund (cumulative 50.00) arrived first, the earlier one (20.00) last.
    later = refund("evt_r2", "re_2", amount=3000, refunded_total=5000, at="2026-03-25 03:55")
    earlier = refund("evt_r1", "re_1", amount=2000, refunded_total=2000, at="2026-03-25 03:41")
    ledger = build_ledger([later, earlier])
    assert sum(r.amount for r in ledger.refunds) == 5000


def test_refund_amount_comes_from_the_refund_not_the_repeated_charge_fields():
    (r,) = build_ledger([refund(amount=3000, charge_amount=19900)]).refunds
    assert r.amount == 3000
    assert r.charge_refunded_total == 3000


def test_events_are_ordered_by_processor_time_not_arrival():
    ledger = build_ledger(
        [
            charge("evt_b", "ch_b", at="2026-03-23 12:00"),
            charge("evt_a", "ch_a", at="2026-03-23 09:00"),
        ]
    )
    assert [c.charge_id for c in ledger.charges] == ["ch_a", "ch_b"]


def test_test_mode_and_unknown_events_are_ignored():
    ledger = build_ledger([charge(live=False)])
    assert ledger.charges == ()
    assert len(ledger.ignored) == 1


def test_dispute_is_recorded_with_its_fee():
    (d,) = build_ledger([dispute(amount=34900, fee=1500)]).disputes
    assert (d.amount, d.fee, d.charge_id) == (34900, 1500, "ch_1")


def test_link_by_payment_intent_even_without_metadata():
    activity, unmatched = link(
        [order(payment_ref="pi_9")], build_ledger([charge(pi="pi_9", order_id=None)])
    )
    assert [c.charge_id for c in activity["ORD-1"].charges] == ["ch_1"]
    assert unmatched.charges == ()


def test_link_by_normalised_metadata_when_payment_intent_is_unknown():
    events = [charge(pi="pi_other", order_id=" ord-1 ")]
    activity, _ = link([order(order_id="ORD-1", payment_ref="pi_1")], build_ledger(events))
    assert [c.charge_id for c in activity["ORD-1"].charges] == ["ch_1"]


def test_payment_intent_wins_over_conflicting_metadata():
    orders = [order("ORD-1", payment_ref="pi_1"), order("ORD-2", payment_ref="pi_2")]
    activity, _ = link(orders, build_ledger([charge(pi="pi_2", order_id="ORD-1")]))
    assert activity["ORD-1"].charges == ()
    assert [c.charge_id for c in activity["ORD-2"].charges] == ["ch_1"]


def test_unknown_charge_is_unmatched_and_every_order_gets_an_activity():
    orders = [order("ORD-1"), order("ORD-2", payment_ref=None)]
    activity, unmatched = link(orders, build_ledger([charge(pi="pi_x", order_id="ORD-512")]))
    assert set(activity) == {"ORD-1", "ORD-2"}
    assert [c.charge_id for c in unmatched.charges] == ["ch_1"]


def test_refunds_and_disputes_link_through_their_own_references():
    activity, _ = link([order()], build_ledger([refund(), dispute()]))
    assert [r.refund_id for r in activity["ORD-1"].refunds] == ["re_1"]
    assert [d.dispute_id for d in activity["ORD-1"].disputes] == ["dp_1"]


def test_real_events_reduce_to_unique_activity(data_dir):
    ledger = build_ledger(read_events(data_dir / "stripe_events.jsonl"))
    assert ledger.duplicates == 4
    assert sum(c.succeeded for c in ledger.charges) == 377
    assert sum(not c.succeeded for c in ledger.charges) == 32
    assert (len(ledger.refunds), len(ledger.disputes), len(ledger.ignored)) == (14, 1, 0)


def test_a_malformed_event_is_named_with_its_missing_field():
    broken = refund()
    del broken.raw["data"]["object"]["refund"]
    with pytest.raises(ValueError, match=r"evt_r1 \(charge\.refunded\).*'refund'"):
        build_ledger([broken])
