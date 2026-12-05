"""Turn the three exports into model objects. Every time-zone conversion happens here."""

import csv
import json
from collections import Counter
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from recon.config import Settings
from recon.model import ORDER_STATUSES, BankLine, Event, Order
from recon.money import to_minor


def books_time(text: str, s: Settings) -> datetime:
    """Harbourline's database writes Dublin wall-clock time with no offset; return UTC.

    Times in the spring-forward gap (01:00-02:00 on the last Sunday of March) do not
    exist in Dublin; zoneinfo reads them with the pre-change offset.
    """
    local = datetime.strptime(text.strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=s.books_tz)
    return local.astimezone(UTC)


def normalize_order_id(raw: str | None) -> str | None:
    """Webhook metadata sometimes has 'ord-100092' or 'ORD-100136 '; the books use 'ORD-100092'."""
    cleaned = (raw or "").strip().upper()
    return cleaned or None


def parse_order(row: Mapping[str, str], s: Settings) -> Order:
    currency = row["currency"].strip().upper()
    status = row["status"].strip().lower()
    if status not in ORDER_STATUSES:
        raise ValueError(f"order {row['order_id']}: unknown status {status!r}")
    return Order(
        order_id=row["order_id"].strip(),
        customer_id=row["customer_id"].strip(),
        created_at=books_time(row["created_at"], s),
        updated_at=books_time(row["updated_at"], s),
        currency=currency,
        amount=to_minor(row["amount"], currency, s),
        status=status,
        refunded=to_minor(row["refunded_amount"], currency, s),
        payment_ref=row["payment_ref"].strip() or None,
    )


def parse_event(raw: Mapping[str, Any]) -> Event:
    if not isinstance(raw, Mapping):
        raise ValueError(f"expected a JSON object, got {type(raw).__name__}")
    live = raw.get("livemode", True)
    if not isinstance(live, bool):  # the text "false" must not count as live
        raise ValueError(f"event {raw.get('id')}: livemode must be true or false, not {live!r}")
    return Event(
        event_id=raw["id"],
        type=raw["type"],
        created=datetime.fromtimestamp(raw["created"], UTC),
        livemode=live,
        raw=dict(raw),
    )


def bank_date(text: str) -> date:
    """Irish bank statements are day-first: '01/04/2026' is 1 April."""
    day, month, year = (int(part) for part in text.strip().split("/"))
    return date(year, month, day)


def read_orders(path: Path, s: Settings) -> list[Order]:
    with path.open(newline="", encoding="utf-8") as f:
        return [parse_order(row, s) for row in csv.DictReader(f)]


def read_events(path: Path) -> list[Event]:
    """All events in the order received, duplicates included: ledger.py deduplicates."""
    events = []
    with path.open(encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                events.append(parse_event(json.loads(line)))
            except KeyError as error:
                raise ValueError(f"{path.name} line {number}: no field {error}") from error
            except (TypeError, ValueError) as error:
                raise ValueError(f"{path.name} line {number}: {error}") from error
    return events


def read_bank_lines(path: Path, s: Settings) -> list[BankLine]:
    seen: Counter[tuple[date, str, str, int]] = Counter()
    lines = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            currency = row["currency"].strip().upper()
            key = (
                bank_date(row["value_date"]),
                row["reference"].strip(),
                currency,
                to_minor(row["amount"], currency, s),
            )
            seen[key] += 1
            lines.append(
                BankLine(
                    value_date=key[0],
                    reference=key[1],
                    description=row["description"].strip(),
                    currency=currency,
                    amount=key[3],
                    occurrence=seen[key],
                )
            )
    return lines
