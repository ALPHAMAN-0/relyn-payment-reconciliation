"""PostgreSQL: idempotent ingestion, the same report as the files, replaceable results.

These need a database: set DATABASE_URL, or run `make test-all` to run them in Docker.
Each test gets a throwaway schema, so they never touch the app's own tables.
"""

import os
from urllib.parse import quote
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from recon import db
from recon.cli import main
from recon.config import DEFAULT_SETTINGS as S
from recon.reconcile import reconcile
from recon.render import to_json, to_markdown
from tests.factories import order

pytestmark = pytest.mark.db

FACTS = {"orders": 420, "processor_events": 424, "bank_lines": 50}


@pytest.fixture
def database_url():
    """DATABASE_URL pointed at a fresh schema that is dropped afterwards."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set")
    schema = f"test_{uuid4().hex[:12]}"
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            separator = "&" if "?" in url else "?"
            yield f"{url}{separator}options={quote(f'-c search_path={schema}')}"
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.fixture
def conn(database_url):
    with db.connect(database_url) as connection:
        db.apply_schema(connection)
        yield connection


def test_ingesting_the_same_files_twice_stores_each_fact_once(conn, exports):
    orders, events, bank = exports
    db.ingest(conn, orders, events, bank)
    db.ingest(conn, orders, events + events, bank)
    assert db.counts(conn) == FACTS


def test_applying_the_schema_again_is_harmless(conn, exports):
    db.ingest(conn, *exports)
    db.apply_schema(conn)
    assert db.counts(conn) == FACTS


def test_the_report_from_the_database_matches_the_files(conn, exports):
    db.ingest(conn, *exports)
    from_db = reconcile(*db.load_facts(conn), S)
    from_files = reconcile(*exports, S)
    assert to_json(from_db, S) == to_json(from_files, S)
    assert to_markdown(from_db, S) == to_markdown(from_files, S)


def test_an_older_copy_of_an_order_never_overwrites_a_newer_one(conn):
    newer = order(status="refunded", refunded=10000, updated="2026-03-24 10:00")
    older = order(status="paid", updated="2026-03-23 10:00")
    db.ingest(conn, [newer], [], [])
    db.ingest(conn, [older], [], [])
    (stored,), _, _ = db.load_facts(conn)
    assert (stored.status, stored.refunded) == ("refunded", 10000)


def test_saving_results_replaces_the_previous_run(conn, exports):
    report = reconcile(*exports, S)
    db.save_results(conn, report, S)
    db.save_results(conn, report, S)
    discrepancies, payouts = db.load_results(conn)
    assert [d["id"] for d in discrepancies] == [f.id for f in report.findings]
    assert len(payouts) == len(report.payouts) == 50


def test_recon_run_through_the_database_twice_gives_identical_files(
    database_url, data_dir, tmp_path, monkeypatch
):
    monkeypatch.setenv("DATABASE_URL", database_url)
    assert main(["run", "--data", str(data_dir), "--out", str(tmp_path / "first")]) == 0
    assert main(["run", "--data", str(data_dir), "--out", str(tmp_path / "second")]) == 0
    for name in ("report.json", "REPORT.md"):
        first, second = (tmp_path / run / name for run in ("first", "second"))
        assert first.read_bytes() == second.read_bytes()
    with db.connect(database_url) as connection:
        assert db.counts(connection) == FACTS
