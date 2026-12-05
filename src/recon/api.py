"""Read-only HTTP API over the latest reconciliation run.

`recon run` saves its results in PostgreSQL; this serves them exactly as report.json lists
them, with filters. Start it with `docker compose up`, or with `uvicorn recon.api:app` when
DATABASE_URL is set. Interactive documentation is at /docs.
"""

import logging
import os
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Annotated, Any

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import AfterValidator, BaseModel

from recon import db
from recon.config import EXPONENTS
from recon.findings import SEVERITIES, TYPES
from recon.payouts import PAYOUT_STATUSES

log = logging.getLogger("recon.api")

Row = dict[str, Any]


@dataclass(frozen=True)
class Results:
    """The latest run: discrepancies most urgent first, payouts by currency and day."""

    discrepancies: list[Row]
    payouts: list[Row]


class Meta(BaseModel):
    count: int


class Page(BaseModel):
    data: list[Row]
    meta: Meta


def latest_results() -> Results:
    """Read the latest run from PostgreSQL. Tests swap this for a run computed in memory."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise HTTPException(503, "DATABASE_URL is not set, so there is no database to read.")
    try:
        with db.connect(url) as conn:
            discrepancies, payouts = db.load_results(conn)
    except psycopg.errors.UndefinedTable:
        raise HTTPException(503, "No reconciliation results yet: run `recon run` first.") from None
    except psycopg.Error as error:
        log.warning("Could not read the latest run: %s", error)
        raise HTTPException(503, "The database is not reachable. Try again shortly.") from None
    return Results(discrepancies, payouts)


def one_of(choices: Iterable[str], *, any_case: bool = False) -> AfterValidator:
    """Refuse a filter value outside `choices` (422), naming the values that are allowed."""
    allowed = tuple(choices)

    def check(value: str | None) -> str | None:
        if value is not None:
            value = value.upper() if any_case else value
            if value not in allowed:
                raise ValueError(f"must be one of: {', '.join(allowed)}")
        return value

    return AfterValidator(check)


TypeFilter = Annotated[
    str | None,
    Query(alias="type", description="Only this kind of discrepancy, e.g. `payout_missing`."),
    one_of(TYPES),
]
SeverityFilter = Annotated[
    str | None, Query(description="Only this priority: high, medium or low."), one_of(SEVERITIES)
]
CurrencyFilter = Annotated[
    str | None,
    Query(description="Only this currency: EUR, GBP, JPY or USD, in any case."),
    one_of(sorted(EXPONENTS), any_case=True),
]
StatusFilter = Annotated[
    str | None,
    Query(description="Only payouts with this outcome, e.g. `missing`."),
    one_of(PAYOUT_STATUSES),
]
LatestRun = Annotated[Results, Depends(latest_results)]

app = FastAPI(
    title="Harbourline payment reconciliation",
    version="1.0.0",
    description="The discrepancies and daily payouts found by the latest `recon run`. "
    "Read-only. Money is an exact decimal string plus an integer in minor units.",
)


@app.get("/health")
def health() -> dict[str, str]:
    """The API is up. Does not touch the database."""
    return {"status": "ok"}


@app.get("/discrepancies")
def discrepancies(
    run: LatestRun,
    type_: TypeFilter = None,
    currency: CurrencyFilter = None,
    severity: SeverityFilter = None,
) -> Page:
    """Every discrepancy of the latest run, most urgent first, as in report.json."""
    return page(run.discrepancies, type=type_, currency=currency, severity=severity)


@app.get("/payouts")
def payouts(run: LatestRun, status: StatusFilter = None, currency: CurrencyFilter = None) -> Page:
    """Every expected daily payout and what reached the bank, as in report.json."""
    return page(run.payouts, status=status, currency=currency)


def page(rows: list[Row], **wanted: str | None) -> Page:
    """The rows whose fields equal every filter given. A filter left out matches all rows."""
    data = [row for row in rows if all(v is None or row[k] == v for k, v in wanted.items())]
    return Page(data=data, meta=Meta(count=len(data)))
