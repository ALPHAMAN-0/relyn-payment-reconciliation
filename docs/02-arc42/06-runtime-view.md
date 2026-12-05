# 6. Runtime view

Four scenarios: a run through the database, the two reconciliation steps, an API query, and a
run that stops on bad data.

## Reconcile through the database

The Engineer runs `recon run` with `DATABASE_URL` set, which is what `make run` and
`make report` do.

```mermaid
sequenceDiagram
    actor eng as Engineer
    participant cli as CLI
    participant parser as Parser
    participant store as Store
    participant db as Database
    participant recon as Reconciler
    participant render as Renderer
    participant rep as Report Files

    eng->>cli: recon run
    cli->>parser: read orders, events and bank lines
    parser-->>cli: records with UTC times and minor units
    cli->>store: exclusive_run
    store->>db: take the run lock
    cli->>store: apply_schema
    Note over cli,db: one transaction from here
    cli->>store: ingest
    store->>db: insert facts keyed on their own identity
    cli->>store: load_facts
    db-->>store: every stored fact
    store-->>cli: orders, events and bank lines
    cli->>recon: reconcile
    recon-->>cli: Report
    cli->>store: save_results
    store->>db: replace the previous results
    Note over cli,db: commit, then release the run lock
    cli->>render: to_json and to_markdown
    cli->>rep: write report.json and REPORT.md
    cli-->>eng: counts on stderr, exit 0
```

Notable points:

- The report is built from what the Database holds, not from the files just read. A second
  run with the same files reads the same facts and writes the same bytes
  (`src/recon/cli.py`, `src/recon/db.py`).
- Storing the facts, building the report and saving the results share one transaction, so a
  run that stops stores nothing. The run lock is a PostgreSQL advisory lock: a second run
  waits for the first (`exclusive_run` in `src/recon/db.py`).
- With `--no-db`, the CLI passes the parsed records straight to `reconcile`.
  `tests/test_db.py` checks that both paths give the same report.

## The two reconciliation steps

Inside `reconcile()`: step 1 of the brief (orders against the processor), then step 2 (the
processor against the bank).

```mermaid
sequenceDiagram
    participant recon as Reconciler
    participant ledger as Ledger
    participant checks as Order Checks
    participant payouts as Payout Matcher
    participant cat as Finding Catalogue

    recon->>recon: latest_orders, unique_events, unique_bank_lines
    recon->>ledger: build_ledger(events)
    ledger-->>recon: charges, refunds and disputes keyed by their own ids
    recon->>checks: find_order_discrepancies(orders, ledger)
    checks->>ledger: link activity to orders
    checks->>cat: new_finding for each rule that fires
    checks-->>recon: step 1 findings
    recon->>payouts: expected_payouts, then match_payouts against the bank
    payouts-->>recon: one match per currency and UTC day
    recon->>payouts: explain_gaps(findings, matches, orders)
    payouts-->>recon: short payouts explained by lost refund events
    recon->>payouts: payout_findings(matches)
    payouts->>cat: new_finding for each payout problem
    recon->>recon: sort by priority, total the exposure, count what was checked and fine
```

Notable points:

- Events are handled in processor time order, not arrival order, and each event id only
  once, so repeated and late webhooks change nothing (`unique_events` in
  `src/recon/reconcile.py`).
- A charge, refund or dispute belongs to an order by its payment intent first, then by the
  order id in its metadata, trimmed and upper-cased (`link` in `src/recon/ledger.py`).
- A refund that the books record but no webhook reported explains a short payout only when
  the currency, the amount and the UTC day all match and there is exactly one candidate. The
  pair is then one finding (`explain_gaps` in `src/recon/payouts.py`,
  [ADR-0006](../04-adr/0006-one-finding-per-money-movement.md)).

## Query the API

The Engineer asks for the latest discrepancies in one currency.

```mermaid
sequenceDiagram
    actor eng as Engineer
    participant routes as API Routes
    participant store as Store
    participant db as Database

    eng->>routes: GET /discrepancies?currency=usd
    alt a filter value is not one of the known values
        routes-->>eng: 422 naming the allowed values
    else DATABASE_URL is not set
        routes-->>eng: 503, there is no database to read
    else the request can be served
        routes->>store: load_results
        store->>db: read the results in report order
        alt no run has saved results yet
            routes-->>eng: 503, run recon run first
        else the database cannot be reached
            routes-->>eng: 503, try again shortly
        else results are there
            db-->>store: discrepancies and payouts
            store-->>routes: rows as in report.json
            routes-->>eng: 200 with data and meta.count
        end
    end
```

Notable points:

- Filter values are checked against the known finding types, priorities, currencies and
  payout statuses; the currency is accepted in any case (`one_of` in `src/recon/api.py`).
- A database error is logged on the server. The response only says that the database is not
  reachable (`latest_results` in `src/recon/api.py`).
- The API never writes. Results change only when `recon run` saves a new run.

## A run that stops on bad data

An events file holds a line that is not an event, or an event without a field the rules need.

```mermaid
sequenceDiagram
    actor eng as Engineer
    participant cli as CLI
    participant parser as Parser
    participant ledger as Ledger
    participant db as Database

    eng->>cli: recon run --events events.jsonl
    cli->>parser: read_events
    alt the line is not JSON, not an object, or livemode is not true or false
        parser-->>cli: ValueError naming the file and line number
    else the line can be read
        parser-->>cli: events
        cli->>ledger: build_ledger, inside reconcile
        ledger-->>cli: ValueError naming the event id, type and missing field
        cli->>db: roll back the run, in database mode
    end
    cli-->>eng: Stopped, one line on stderr, exit 1
```

Notable points:

- No report is written, so the previous `REPORT.md` and `report.json` stay as they were, and
  the Database keeps nothing from the failed run (`src/recon/cli.py`).
- A missing `DATABASE_URL` stops the run before any work, with exit code 2 and a hint to use
  `docker compose up` or `--no-db`.
- An unknown order status, an amount with more decimals than its currency allows, and a
  currency without a contract stop the run the same way (`src/recon/parse.py`,
  `src/recon/money.py`).

**Evidence:** `src/recon/cli.py`, `src/recon/db.py`, `src/recon/reconcile.py`, `src/recon/ledger.py`, `src/recon/payouts.py`, `src/recon/api.py`, `src/recon/parse.py`
