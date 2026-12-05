"""`recon run`: one command from the three exports to report.json and REPORT.md."""

import json
import logging
import shutil
from pathlib import Path

from recon.cli import main
from recon.config import DEFAULT_SETTINGS as S
from recon.reconcile import reconcile
from recon.render import to_json, to_markdown

ROOT = Path(__file__).resolve().parent.parent


def run(*args: str) -> int:
    return main(["run", *args])


def test_run_without_a_database_writes_both_reports(tmp_path, data_dir):
    assert run("--data", str(data_dir), "--out", str(tmp_path), "--no-db") == 0
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["summary"]["discrepancies"] == 17
    markdown = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    assert markdown.startswith("# Harbourline payment reconciliation")


def test_feeding_the_events_file_twice_changes_nothing(tmp_path, data_dir):
    events = str(data_dir / "stripe_events.jsonl")
    run("--data", str(data_dir), "--out", str(tmp_path / "once"), "--no-db")
    run(
        *("--data", str(data_dir), "--out", str(tmp_path / "twice"), "--no-db"),
        *("--events", events, "--events", events),
    )
    for name in ("report.json", "REPORT.md"):
        assert (tmp_path / "once" / name).read_bytes() == (tmp_path / "twice" / name).read_bytes()


def test_database_mode_without_a_url_says_what_to_do(tmp_path, data_dir, monkeypatch, caplog):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with caplog.at_level(logging.ERROR):
        assert run("--data", str(data_dir), "--out", str(tmp_path)) == 2
    assert "DATABASE_URL" in caplog.text
    assert "--no-db" in caplog.text
    assert not (tmp_path / "report.json").exists()


def test_a_broken_export_stops_the_run_and_names_the_problem(tmp_path, data_dir, caplog):
    broken = tmp_path / "data"
    shutil.copytree(data_dir, broken)
    orders = broken / "orders.csv"
    rows = orders.read_text(encoding="utf-8").splitlines()
    rows[2] = rows[2].replace(",paid,", ",shipped,")  # ORD-100002
    orders.write_text("\n".join(rows) + "\n", encoding="utf-8")
    with caplog.at_level(logging.ERROR):
        assert run("--data", str(broken), "--out", str(tmp_path / "out"), "--no-db") == 1
    assert "ORD-100002" in caplog.text
    assert "shipped" in caplog.text
    assert not (tmp_path / "out" / "report.json").exists()


def test_committed_reports_are_what_the_code_produces(exports):
    """REPORT.md and report.json in the repository must be regenerated after any change."""
    report = reconcile(*exports, S)
    assert (ROOT / "report.json").read_text(encoding="utf-8") == to_json(report, S)
    assert (ROOT / "REPORT.md").read_text(encoding="utf-8") == to_markdown(report, S)


def test_a_malformed_event_stops_the_run_and_names_it(tmp_path, data_dir, caplog):
    events = tmp_path / "events.jsonl"
    bad = {"id": "evt_bad", "type": "charge.refunded", "created": 1774260000, "livemode": True}
    events.write_text(json.dumps(bad | {"data": {"object": {"id": "ch_1"}}}) + "\n")
    with caplog.at_level(logging.ERROR):
        code = run(
            *("--data", str(data_dir), "--out", str(tmp_path / "out"), "--no-db"),
            *("--events", str(events)),
        )
    assert code == 1
    assert "evt_bad" in caplog.text
    assert not (tmp_path / "out" / "report.json").exists()
