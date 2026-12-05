"""PostgreSQL: idempotent ingestion, the same report as the files, replaceable results.

These need a database: set DATABASE_URL, or run `make test-all` to run them in Docker.
Each test gets a throwaway schema (see conftest.py), so they never touch the app's tables.
"""

import json
from urllib.parse import quote

import psycopg
import pytest

from recon import db
from recon.cli import main
from recon.config import DEFAULT_SETTINGS as S
from recon.reconcile import reconcile
from recon.render import to_json, to_markdown
from tests.factories import order

pytestmark = pytest.mark.db

FACTS = {"orders": 420, "processor_events": 424, "bank_lines": 50}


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


def test_only_one_run_at_a_time(database_url):
    with db.connect(database_url) as first, db.connect(database_url) as second:
        second.execute("SET lock_timeout = '200ms'")
        lock_held = pytest.raises(psycopg.errors.LockNotAvailable)
        with db.exclusive_run(first), lock_held, db.exclusive_run(second):
            pass
        with db.exclusive_run(second):  # free again once the first run has ended
            pass


def test_recon_run_waits_for_a_run_in_progress(database_url, data_dir, tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url + quote(" -c lock_timeout=200ms"))
    with db.connect(database_url) as other, db.exclusive_run(other):
        assert main(["run", "--data", str(data_dir), "--out", str(tmp_path)]) == 1
    assert not (tmp_path / "report.json").exists()


def test_a_run_that_fails_stores_nothing(database_url, data_dir, tmp_path, monkeypatch):
    """A malformed event must not stay in the database and stop every later run."""
    monkeypatch.setenv("DATABASE_URL", database_url)
    events = tmp_path / "events.jsonl"
    bad = {"id": "evt_bad", "type": "charge.refunded", "created": 1774260000, "livemode": True}
    events.write_text(json.dumps(bad | {"data": {"object": {"id": "ch_1"}}}) + "\n")
    out = tmp_path / "out"
    assert main(["run", "--data", str(data_dir), "--events", str(events), "--out", str(out)]) == 1
    with db.connect(database_url) as connection:
        assert db.counts(connection) == {"orders": 0, "processor_events": 0, "bank_lines": 0}
    # Once the export is put right, the next run works.
    assert main(["run", "--data", str(data_dir), "--out", str(out)]) == 0
