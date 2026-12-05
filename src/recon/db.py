"""PostgreSQL: the facts as received, and the results of the latest run.

Ingestion is idempotent because every table is keyed by the facts' own identity: an event
by its id, an order by its id (keeping the newest version), a bank line by its date,
reference, currency, amount and occurrence. Results are replaced as a whole. No ORM: the
SQL is short enough to read in one go.
"""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from importlib.resources import files
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import TupleRow
from psycopg.types.json import Jsonb

from recon.config import Settings
from recon.findings import TYPES
from recon.model import BankLine, Event, Order
from recon.parse import parse_event
from recon.reconcile import Report
from recon.render import finding_to_dict, payout_to_dict

Connection = psycopg.Connection[TupleRow]

UPSERT_ORDER = """
    INSERT INTO orders (order_id, customer_id, created_at, updated_at, currency,
                        amount_minor, status, refunded_minor, payment_ref)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (order_id) DO UPDATE SET
        customer_id = excluded.customer_id,
        created_at = excluded.created_at,
        updated_at = excluded.updated_at,
        currency = excluded.currency,
        amount_minor = excluded.amount_minor,
        status = excluded.status,
        refunded_minor = excluded.refunded_minor,
        payment_ref = excluded.payment_ref
    WHERE excluded.updated_at >= orders.updated_at
"""

INSERT_EVENT = """
    INSERT INTO processor_events (event_id, type, created, livemode, body)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (event_id) DO NOTHING
"""

INSERT_BANK_LINE = """
    INSERT INTO bank_lines (value_date, reference, currency, amount_minor, occurrence,
                            description)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT DO NOTHING
"""


def connect(url: str) -> Connection:
    """Autocommit; every write below wraps itself in a transaction."""
    return psycopg.connect(url, autocommit=True)


@contextmanager
def exclusive_run(conn: Connection) -> Iterator[None]:
    """One `recon run` at a time: a second run waits until the first has saved its results.

    Facts are safe to store concurrently, but two runs saving results at once would mix them.
    """
    conn.execute("SELECT pg_advisory_lock(hashtext('recon run'))")
    try:
        yield
    finally:
        if not conn.closed:
            conn.execute("SELECT pg_advisory_unlock(hashtext('recon run'))")


def apply_schema(conn: Connection) -> None:
    conn.execute(files("recon").joinpath("schema.sql").read_text(encoding="utf-8"))


def ingest(
    conn: Connection,
    orders: Iterable[Order],
    events: Iterable[Event],
    bank: Iterable[BankLine],
) -> None:
    """Store the facts. Safe to repeat: nothing is stored twice, and orders only move forward."""
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            UPSERT_ORDER,
            [
                (
                    o.order_id,
                    o.customer_id,
                    o.created_at,
                    o.updated_at,
                    o.currency,
                    o.amount,
                    o.status,
                    o.refunded,
                    o.payment_ref,
                )
                for o in orders
            ],
        )
        cur.executemany(
            INSERT_EVENT,
            [(e.event_id, e.type, e.created, e.livemode, Jsonb(e.raw)) for e in events],
        )
        cur.executemany(
            INSERT_BANK_LINE,
            [
                (b.value_date, b.reference, b.currency, b.amount, b.occurrence, b.description)
                for b in bank
            ],
        )


def load_facts(conn: Connection) -> tuple[list[Order], list[Event], list[BankLine]]:
    """Everything stored so far, ready for reconcile()."""
    orders = [
        Order(
            order_id=row[0],
            customer_id=row[1],
            created_at=row[2],
            updated_at=row[3],
            currency=row[4],
            amount=row[5],
            status=row[6],
            refunded=row[7],
            payment_ref=row[8],
        )
        for row in conn.execute(
            "SELECT order_id, customer_id, created_at, updated_at, currency, amount_minor,"
            " status, refunded_minor, payment_ref FROM orders ORDER BY order_id"
        )
    ]
    events = [
        parse_event(body)
        for (body,) in conn.execute("SELECT body FROM processor_events ORDER BY created, event_id")
    ]
    bank = [
        BankLine(
            value_date=row[0],
            reference=row[1],
            description=row[2],
            currency=row[3],
            amount=row[4],
            occurrence=row[5],
        )
        for row in conn.execute(
            "SELECT value_date, reference, description, currency, amount_minor, occurrence"
            " FROM bank_lines ORDER BY value_date, currency, reference, occurrence"
        )
    ]
    return orders, events, bank


def counts(conn: Connection) -> dict[str, int]:
    """How many distinct facts are stored."""
    out = {}
    for table in ("orders", "processor_events", "bank_lines"):
        query = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
        row = conn.execute(query).fetchone()
        out[table] = row[0] if row else 0
    return out


def save_results(conn: Connection, report: Report, s: Settings) -> None:
    """Replace the previous run's results, all at once."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM discrepancies")
        cur.execute("DELETE FROM payouts")
        cur.executemany(
            "INSERT INTO discrepancies (position, id, type, severity, currency, body)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (i, f.id, f.type, TYPES[f.type].severity, f.currency, Jsonb(finding_to_dict(f, s)))
                for i, f in enumerate(report.findings)
            ],
        )
        cur.executemany(
            "INSERT INTO payouts (position, currency, activity_date, status, body)"
            " VALUES (%s, %s, %s, %s, %s)",
            [
                (i, m.currency, m.activity_date, m.status, Jsonb(payout_to_dict(m, s)))
                for i, m in enumerate(report.payouts)
            ],
        )


def load_results(conn: Connection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The latest run's discrepancies and payouts, as report.json lists them."""
    discrepancies = [
        body for (body,) in conn.execute("SELECT body FROM discrepancies ORDER BY position")
    ]
    payouts = [body for (body,) in conn.execute("SELECT body FROM payouts ORDER BY position")]
    return discrepancies, payouts
