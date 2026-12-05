import json
from datetime import UTC, date, datetime

import pytest

from recon.config import DEFAULT_SETTINGS as S
from recon.parse import (
    books_time,
    normalize_order_id,
    parse_event,
    parse_order,
    read_bank_lines,
    read_events,
    read_orders,
)

ORDER_ROW = {
    "order_id": "ORD-100008",
    "customer_id": "CUS-37804",
    "created_at": "2026-03-23 09:02:29",
    "updated_at": "2026-03-23 09:19:29",
    "currency": "GBP",
    "amount": "59.50",
    "status": "cancelled",
    "refunded_amount": "0.00",
    "payment_ref": "pi_pzu8iJuF5pRs57l06ZRwYhWf",
}


def test_order_times_before_dst_are_utc_plus_zero():
    assert books_time("2026-03-23 09:02:29", S) == datetime(2026, 3, 23, 9, 2, 29, tzinfo=UTC)


def test_order_times_after_dst_are_utc_plus_one():
    # Dublin moved to Irish Summer Time (UTC+1) on 29 March 2026.
    assert books_time("2026-03-30 12:00:00", S) == datetime(2026, 3, 30, 11, 0, 0, tzinfo=UTC)


def test_parse_order_converts_money_and_times():
    order = parse_order(ORDER_ROW, S)
    assert order.amount == 5950
    assert order.refunded == 0
    assert order.status == "cancelled"
    assert order.payment_ref == "pi_pzu8iJuF5pRs57l06ZRwYhWf"
    assert order.updated_at == datetime(2026, 3, 23, 9, 19, 29, tzinfo=UTC)


def test_empty_payment_ref_becomes_none():
    assert parse_order({**ORDER_ROW, "payment_ref": ""}, S).payment_ref is None


def test_jpy_order_amount_written_with_decimals():
    assert parse_order({**ORDER_ROW, "currency": "JPY", "amount": "3000.00"}, S).amount == 3000


def test_unknown_order_status_is_rejected():
    with pytest.raises(ValueError, match="shipped"):
        parse_order({**ORDER_ROW, "status": "shipped"}, S)


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        ("ORD-100002", "ORD-100002"),
        ("ord-100092", "ORD-100092"),
        ("ORD-100136 ", "ORD-100136"),
        ("", None),
        (None, None),
    ],
)
def test_normalize_order_id(raw, normalized):
    assert normalize_order_id(raw) == normalized


def test_event_timestamp_is_utc():
    raw = {
        "id": "evt_1",
        "type": "charge.succeeded",
        "created": 1774245930,
        "livemode": True,
        "data": {"object": {"id": "ch_1"}},
    }
    event = parse_event(raw)
    assert event.created == datetime(2026, 3, 23, 6, 5, 30, tzinfo=UTC)
    assert event.obj == {"id": "ch_1"}
    assert event.livemode is True


def test_bank_dates_are_day_first_and_repeats_are_numbered(tmp_path):
    statement = tmp_path / "bank.csv"
    statement.write_text(
        "value_date,reference,description,currency,amount\n"
        '01/04/2026,TRF1,STRIPE PAYOUT EUR,EUR,"3,118.65"\n'
        "01/04/2026,TRF2,STRIPE PAYOUT JPY,JPY,2892\n"
        '01/04/2026,TRF1,STRIPE PAYOUT EUR,EUR,"3,118.65"\n'
    )
    lines = read_bank_lines(statement, S)
    assert [(b.reference, b.occurrence) for b in lines] == [("TRF1", 1), ("TRF2", 1), ("TRF1", 2)]
    assert lines[0].value_date == date(2026, 4, 1)
    assert lines[0].amount == 311865
    assert lines[1].amount == 2892


def test_real_exports_parse_completely(data_dir):
    orders = read_orders(data_dir / "orders.csv", S)
    events = read_events(data_dir / "stripe_events.jsonl")
    bank = read_bank_lines(data_dir / "bank_settlements.csv", S)
    assert (len(orders), len(events), len(bank)) == (420, 428, 50)
    assert [(b.reference, b.value_date) for b in bank if b.occurrence > 1] == [
        ("TRF0566107079", date(2026, 3, 30))
    ]


def test_events_file_with_blank_lines(tmp_path):
    raw = {"id": "evt_1", "type": "charge.failed", "created": 1, "data": {"object": {}}}
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(raw) + "\n\n")
    assert [e.event_id for e in read_events(path)] == ["evt_1"]


@pytest.mark.parametrize("value", ["false", "true", 0, None])
def test_livemode_must_be_true_or_false(value):
    raw = {"id": "evt_1", "type": "charge.failed", "created": 1, "livemode": value}
    with pytest.raises(ValueError, match=r"evt_1.*livemode"):
        parse_event(raw)


def test_a_line_that_is_not_an_event_is_named(tmp_path):
    good = {"id": "evt_1", "type": "charge.failed", "created": 1, "data": {"object": {}}}
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(good) + "\n[1, 2]\n")
    with pytest.raises(ValueError, match=r"events\.jsonl line 2"):
        read_events(path)
