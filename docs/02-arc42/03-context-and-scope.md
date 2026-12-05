# 3. Context and scope

What crosses the boundary of the service, and what stays outside it.

## Business context

| Actor / partner | What it sends to the system | What it gets back |
|-----------------|-----------------------------|-------------------|
| Finance Lead | The three exports, through the Engineer (`BRIEF.md`) | `REPORT.md`: what is wrong, the money at stake per currency, what to do |
| Engineer | `recon run` commands and API queries | `report.json`, log lines, JSON from the API |
| Booking Application | `orders.csv`: the orders as stored in its database, with Dublin local times | Nothing: the service only reads its export |
| Payment Processor | `stripe_events.jsonl`: webhook events, delivered at least once and not always in order | Nothing |
| Bank | `bank_settlements.csv`: the payout lines of the statement | Nothing |

## Technical context

| Interface | Protocol / format | Channel |
|-----------|-------------------|---------|
| Orders export | CSV; Dublin local times; decimal amounts, written `3000.00` even for JPY | File `data/orders.csv` |
| Processor events | JSON Lines, one webhook per line; Unix timestamps; integer minor units | File `data/stripe_events.jsonl`, or any file given with `--events` |
| Bank statement | CSV; day-first dates (`01/04/2026`); amounts with thousands separators (`3,118.65`) | File `data/bank_settlements.csv` |
| Reports | Markdown, and canonical JSON (sorted keys, amounts as exact strings) | Files `REPORT.md` and `report.json` in the `--out` folder |
| Command line | `recon run [--data DIR] [--events FILE] [--out DIR] [--no-db]` | A shell, or the `reconcile` Compose service |
| Database | SQL over TCP, psycopg 3 | `DATABASE_URL` |
| REST API | JSON over HTTP: `GET /health`, `GET /discrepancies`, `GET /payouts`; OpenAPI docs at `/docs` | `127.0.0.1:8000` |

Diagram: [C4 Level 1: System Context](../03-c4-model/01-system-context.md)

## Scope

Inside the service:

- Reading and validating the three exports.
- Storing the facts idempotently in PostgreSQL.
- Both reconciliation steps, the fee check, the exposure totals and the list of data that was
  checked and found fine.
- Writing `REPORT.md` and `report.json`, and serving the latest results read-only.

Outside the service:

- Fetching data. There is no live connection to the Booking Application, the Payment Processor
  or the Bank; the service reads exported files.
- Acting on findings. Refunds, dispute responses and corrections to the books are done by
  people, guided by the recommended actions.
- Currency conversion. Exposure stays in each currency.
- User accounts and logins. The API is reachable from the local machine only.
- Scheduling. A person or a scheduler starts each run.

**Evidence:** `BRIEF.md`, `data/`, `src/recon/cli.py`, `src/recon/api.py`, `docker-compose.yml`
