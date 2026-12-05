"""The API serves the latest run: GET /discrepancies and GET /payouts, with filters.

Most tests stand the run computed in memory in for the database. The ones marked db read
what `recon run` saved in PostgreSQL.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from recon import db
from recon.api import Results, app, latest_results
from recon.config import DEFAULT_SETTINGS as S
from recon.reconcile import reconcile
from recon.render import finding_to_dict, payout_to_dict

REPORT_JSON = Path(__file__).resolve().parent.parent / "report.json"
REPORT = json.loads(REPORT_JSON.read_text(encoding="utf-8"))

USD = [
    "payout_missing:USD:2026-04-02",
    "amount_mismatch:ORD-100124",
    "paid_without_payment:ORD-100267",
]


@pytest.fixture(scope="module")
def results(exports) -> Results:
    report = reconcile(*exports, S)
    return Results(
        discrepancies=[finding_to_dict(f, S) for f in report.findings],
        payouts=[payout_to_dict(m, S) for m in report.payouts],
    )


@pytest.fixture
def client(results):
    """The API over the run computed in memory."""
    app.dependency_overrides[latest_results] = lambda: results
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def live_client():
    """The API over the database named by DATABASE_URL, as in production."""
    app.dependency_overrides.clear()
    return TestClient(app)


def ids(response) -> list[str]:
    return [d["id"] for d in response.json()["data"]]


def test_health_answers_without_a_database(live_client, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = live_client.get("/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_discrepancies_are_exactly_those_in_report_json(client):
    response = client.get("/discrepancies")
    assert response.status_code == 200
    assert response.json() == {"data": REPORT["discrepancies"], "meta": {"count": 17}}


def test_payouts_are_exactly_those_in_report_json(client):
    response = client.get("/payouts")
    assert response.status_code == 200
    assert response.json() == {"data": REPORT["payouts"], "meta": {"count": 50}}


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (
            "type=fee_above_contract",
            [
                "fee_above_contract:ch_Snxc4Tp7Upzo1dpYKMeRjAmb",
                "fee_above_contract:ch_llHVevNgFR7tlbMiSWcjDn8v",
                "fee_above_contract:ch_pTD1bNzyygmA5vMqRLDlABwZ",
            ],
        ),
        ("currency=USD", USD),
        ("currency=usd", USD),
        (
            "severity=high&currency=GBP",
            ["payment_on_cancelled_order:ORD-100008", "paid_without_payment:ORD-100242"],
        ),
        ("currency=JPY", []),
    ],
)
def test_discrepancies_can_be_filtered(client, query, expected):
    response = client.get(f"/discrepancies?{query}")
    assert response.status_code == 200
    assert ids(response) == expected
    assert response.json()["meta"] == {"count": len(expected)}


def test_the_missing_payout(client):
    (payout,) = client.get("/payouts?status=missing").json()["data"]
    assert (payout["currency"], payout["activity_date"], payout["value_date"]) == (
        "USD",
        "2026-04-02",
        "2026-04-04",
    )
    assert payout["expected"] == {"amount": "685.60", "amount_minor": 68560}
    assert payout["received"] is None


def test_the_explained_payout_names_its_cause(client):
    (payout,) = client.get("/payouts?status=explained&currency=eur").json()["data"]
    assert payout["explained_by"] == "refund_event_missing:ORD-100226"
    assert payout["difference"] == {"amount": "-150.00", "amount_minor": -15000}


def test_payouts_can_be_filtered_by_currency_and_status(client):
    data = client.get("/payouts?currency=GBP&status=matched").json()["data"]
    assert data
    assert {(p["currency"], p["status"]) for p in data} == {("GBP", "matched")}


@pytest.mark.parametrize(
    ("path", "field", "allowed"),
    [
        ("/discrepancies?type=lost_money", "type", "fee_above_contract"),
        ("/discrepancies?currency=CHF", "currency", "EUR, GBP, JPY, USD"),
        ("/discrepancies?severity=urgent", "severity", "high, medium, low"),
        ("/payouts?status=late", "status", "missing"),
        ("/payouts?currency=EURO", "currency", "EUR, GBP, JPY, USD"),
    ],
)
def test_an_unknown_filter_value_is_refused_with_the_allowed_values(client, path, field, allowed):
    response = client.get(path)
    assert response.status_code == 422
    (error,) = response.json()["detail"]
    assert error["loc"] == ["query", field]
    assert allowed in error["msg"]


def test_without_a_database_url_the_api_says_what_is_missing(live_client, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = live_client.get("/discrepancies")
    assert response.status_code == 503
    assert "DATABASE_URL" in response.json()["detail"]


def test_an_unreachable_database_gives_503_without_internals(live_client, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://recon@127.0.0.1:1/recon")
    response = live_client.get("/payouts")
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "127.0.0.1" not in detail
    assert "refused" not in detail.lower()


def test_the_api_documents_itself(live_client):
    paths = live_client.get("/openapi.json").json()["paths"]
    assert {"/health", "/discrepancies", "/payouts"} <= set(paths)


@pytest.mark.db
def test_the_api_serves_what_recon_run_saved(database_url, live_client, monkeypatch, exports):
    with db.connect(database_url) as conn:
        db.apply_schema(conn)
        db.save_results(conn, reconcile(*exports, S), S)
    monkeypatch.setenv("DATABASE_URL", database_url)
    assert live_client.get("/discrepancies").json()["data"] == REPORT["discrepancies"]
    assert ids(live_client.get("/discrepancies?currency=USD")) == USD
    missing = live_client.get("/payouts?status=missing").json()["data"]
    assert [(p["currency"], p["activity_date"]) for p in missing] == [("USD", "2026-04-02")]


@pytest.mark.db
def test_before_any_run_the_api_says_to_run_recon_first(database_url, live_client, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url)  # a fresh schema: no tables yet
    response = live_client.get("/discrepancies")
    assert response.status_code == 503
    assert "recon run" in response.json()["detail"]
