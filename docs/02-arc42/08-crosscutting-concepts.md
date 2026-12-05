# 8. Crosscutting concepts

Ideas that apply across all the building blocks.

## Domain model

Orders come from the books. Charges, refunds and disputes are rebuilt from processor events.
Bank lines come from the statement. The Payout Matcher derives one expected payout per
currency and UTC day, and each problem becomes a finding with its money at stake. Diagram:
[C4 Level 4](../03-c4-model/04-code.md). Source: `src/recon/model.py`, `src/recon/payouts.py`.

## Money

Every amount is an integer in the currency's minor unit (cents, or whole yen for JPY), from
parsing to output. The only calculation that can produce a fraction, the contracted fee, uses
`Decimal` and rounds half-up in `contract_fee`. `report.json` writes each amount twice, as an
exact decimal string and as `amount_minor`, and never as a float. Amounts in different
currencies are never added together. Source: `src/recon/money.py`, `src/recon/render.py`,
[ADR-0002](../04-adr/0002-store-money-as-integer-minor-units.md).

## Time

Order times are Dublin wall-clock times, converted to UTC when parsed; Ireland moved to summer
time on 29 March 2026, inside the period. Processor timestamps are already UTC. The payout day
is the UTC day of the processor timestamp, and the bank value date is two calendar days later,
weekends included. ruff's DTZ rules reject naive datetimes. Source: `src/recon/parse.py`,
`src/recon/payouts.py`, `pyproject.toml`, [ADR-0003](../04-adr/0003-group-payouts-by-utc-day.md).

## Idempotency and deduplication

Each fact is keyed on its own identity: an event by its id, an order by its id (the newest
`updated_at` wins), a bank line by value date, reference, currency, amount and occurrence. The
Store enforces this with `ON CONFLICT`. The Reconciler applies the same rules in memory
(`latest_orders`, `unique_events`, `unique_bank_lines`), so `--no-db` and the database give the
same report. A line that the statement really lists twice is kept, as occurrence 2. Source:
`src/recon/db.py`, `src/recon/reconcile.py`, `src/recon/parse.py`,
[ADR-0004](../04-adr/0004-key-ingestion-on-natural-identities.md).

## Persistence and transactions

psycopg 3, without an ORM. The schema is applied on every run and is safe to repeat. A run
holds a PostgreSQL advisory lock. Inside one transaction it stores its facts, reads them all
back, reconciles them and replaces the previous results. A run that stops therefore stores
nothing, and two runs never mix their results. The API only reads. Source: `src/recon/db.py`,
`src/recon/schema.sql`, `src/recon/cli.py`.

## Input validation and error handling

The Parser rejects what it cannot read with certainty: an unknown order status, an amount
with more decimals than its currency allows, an unknown currency, a `livemode` that is not
`true` or `false`, a line that is not a JSON object. Each error names the file and line, or the
event id, type and missing field. The CLI turns it into one line on stderr and exit code 1, and
writes no report; a missing `DATABASE_URL` gives exit code 2. The API checks every filter
against the known values and answers 422 with the allowed values, or 503 with a short reason
when there is nothing to read. Source: `src/recon/parse.py`, `src/recon/money.py`,
`src/recon/ledger.py`, `src/recon/cli.py`, `src/recon/api.py`.

## Logging

Standard `logging` to stderr, message only. A run logs what it read (orders, events, repeated
deliveries, bank lines), what the database holds afterwards, and how many discrepancies it
wrote. The API logs a warning when the database cannot be reached. Source: `src/recon/cli.py`,
`src/recon/api.py`.

## Security

- No secrets in the repository. The database uses trust authentication inside the Compose
  network and publishes no port, so there is no password to store. `.gitignore` and
  `.dockerignore` exclude `.env` files and key files.
- The API is published on `127.0.0.1` only, is read-only, and never returns database error
  details.
- The application containers run as a non-root user with a read-only root file system, no
  Linux capabilities and `no-new-privileges`.
- SQL uses bound parameters. The one table name built into a query goes through
  `sql.Identifier`.
- Commits are scanned with gitleaks before they are made and pushed. This is a working rule,
  not code.

Source: `docker-compose.yml`, `Dockerfile`, `.gitignore`, `.dockerignore`, `src/recon/db.py`,
`src/recon/api.py`.

## Configuration

Business rules live in one frozen `Settings` value: the contracted fee per currency, the
currency exponents, the books' time zone (Europe/Dublin), the payout time zone (UTC) and the
payout lag (two days). Every rule receives it as an argument, so a test or a live change can
swap one value. The only environment variable the code reads is `DATABASE_URL`
([§7](07-deployment-view.md#configuration)). Source: `src/recon/config.py`.

## Report wording

Each finding type's title, priority, money category, first step and full action live in
`TYPES`, apart from the rules that detect problems, so the wording can change without touching
a rule. `REPORT.md` is always generated from the code, and a test fails if the committed report
differs from what the code produces. Source: `src/recon/findings.py`, `src/recon/render.py`,
`tests/test_cli.py`.

## Testing approach

Tests were written before the code they cover, in pairs of commits marked `(RED)` and
`(GREEN)`. Unit tests build small cases with factories (`tests/factories.py`). An acceptance
test pins the 17 discrepancies in the real exports and the look-alikes that must stay clean.
Robustness tests feed files twice, shuffle events and change the machine's time zone. Database
tests each run in a throwaway schema. API tests use FastAPI's test client. Tests that need
PostgreSQL are marked `db`. Source: `tests/`, `pyproject.toml`.

**Evidence:** `src/recon/`, `tests/`, `docker-compose.yml`, `Dockerfile`, `pyproject.toml`
