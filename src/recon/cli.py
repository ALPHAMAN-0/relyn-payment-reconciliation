"""`recon run`: read the three exports, reconcile them, write report.json and REPORT.md.

With DATABASE_URL set, the facts are stored in PostgreSQL first (idempotent), the report is
built from what the database holds, and the results are saved for the API, all in one
transaction. With --no-db, everything happens in memory and gives the same files.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

import psycopg

from recon import db
from recon.config import DEFAULT_SETTINGS, Settings
from recon.parse import read_bank_lines, read_events, read_orders
from recon.reconcile import Report, reconcile, unique_events
from recon.render import to_json, to_markdown

log = logging.getLogger("recon")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    database_url = None if args.no_db else os.environ.get("DATABASE_URL")
    if not args.no_db and not database_url:
        log.error(
            "DATABASE_URL is not set. Start the stack with `docker compose up`, "
            "or reconcile in memory with --no-db."
        )
        return 2
    events = args.events or [args.data / "stripe_events.jsonl"]
    try:
        report = run(args.data, events, args.out, database_url=database_url)
    except (OSError, ValueError, KeyError, psycopg.Error) as error:
        log.error("Stopped: %s", error)
        return 1
    log.info(
        "%d discrepancies. Wrote %s and %s.",
        len(report.findings),
        args.out / "report.json",
        args.out / "REPORT.md",
    )
    return 0


def run(
    data: Path,
    event_files: list[Path],
    out: Path,
    *,
    database_url: str | None,
    s: Settings = DEFAULT_SETTINGS,
) -> Report:
    orders = read_orders(data / "orders.csv", s)
    events = [e for path in event_files for e in read_events(path)]
    bank = read_bank_lines(data / "bank_settlements.csv", s)
    repeats = len(events) - len(unique_events(events))
    log.info(
        "Read %d orders, %d processor events (%d repeated deliveries) and %d bank lines.",
        len(orders),
        len(events),
        repeats,
        len(bank),
    )
    if database_url:
        with db.connect(database_url) as conn, db.exclusive_run(conn):
            db.apply_schema(conn)
            # Facts, report and results commit together: a run that stops stores nothing,
            # so one bad event cannot stay behind and stop every later run.
            with conn.transaction():
                db.ingest(conn, orders, events, bank)
                report = reconcile(*db.load_facts(conn), s)
                db.save_results(conn, report, s)
            log.info("Database now holds %s.", db.counts(conn))
    else:
        report = reconcile(orders, events, bank, s)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(to_json(report, s), encoding="utf-8", newline="\n")
    (out / "REPORT.md").write_text(to_markdown(report, s), encoding="utf-8", newline="\n")
    return report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recon", description="Reconcile orders, payment processor events and bank payouts."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run_cmd = commands.add_parser("run", help="reconcile and write report.json and REPORT.md")
    run_cmd.add_argument(
        "--data",
        type=Path,
        default=Path("data"),
        help="folder with orders.csv, stripe_events.jsonl and bank_settlements.csv",
    )
    run_cmd.add_argument(
        "--events",
        type=Path,
        action="append",
        help="an events file; repeat to feed several (default: DATA/stripe_events.jsonl)",
    )
    run_cmd.add_argument(
        "--out", type=Path, default=Path("."), help="folder for report.json and REPORT.md"
    )
    run_cmd.add_argument(
        "--no-db", action="store_true", help="reconcile in memory, without PostgreSQL"
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
