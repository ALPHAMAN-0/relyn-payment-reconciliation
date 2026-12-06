# Harbourline payment reconciliation

Reconciles Harbourline's orders, payment processor webhook events and bank payouts for one
period. It reports every discrepancy with the money at stake and what to do about it.

- **For the finance lead:** [REPORT.md](REPORT.md)
- **For machines:** [report.json](report.json)
- **Why it is built this way:** [DECISIONS.md](DECISIONS.md) and the [docs](docs/README.md)
- **How AI was used:** [AI_USAGE.md](AI_USAGE.md)
- **The brief:** [BRIEF.md](BRIEF.md)

## Run it

With Docker, nothing else is needed:

```bash
make run        # same as: docker compose up --build
```

This starts PostgreSQL and runs the reconciliation once, which writes `REPORT.md` and
`report.json` into this folder. It then serves the API on http://127.0.0.1:8000, with
interactive docs at `/docs`. Stop it with Ctrl+C.

| Command | What it does |
|---------|--------------|
| `make run` | PostgreSQL, the reconcile job, then the API |
| `make report` | Reconcile once through PostgreSQL and rewrite both reports |
| `make test-all` | Every test, the PostgreSQL ones included, in Docker |
| `make reset` | Stop everything and delete the database volume |
| `make local` | The same reports without Docker or a database (needs [uv](https://docs.astral.sh/uv/)) |
| `make test` | The tests that need no database (needs uv) |
| `make lint` | ruff and mypy (needs uv) |

The database keeps every fact it has seen, so feeding the same files again changes nothing.
After a **corrected** export, run `make reset` first, or lines removed from the export stay in
the database.

## What it found

17 discrepancies in EUR, GBP and USD; JPY is clean. Details and actions are in
[REPORT.md](REPORT.md).

| Currency | Money at stake | Of which cash at risk |
|----------|---------------:|----------------------:|
| EUR | 856.50 | 433.50 |
| GBP | 794.73 | 709.73 |
| USD | 879.60 | 879.60 |
| JPY | 0 | 0 |

"Cash at risk" leaves out records that are wrong while the cash itself is right.

## The API

```bash
curl -s http://127.0.0.1:8000/discrepancies | jq .meta.count     # 17
curl -s 'http://127.0.0.1:8000/discrepancies?currency=usd&severity=high'
curl -s 'http://127.0.0.1:8000/payouts?status=missing'
```

`GET /discrepancies` filters by `type`, `currency` and `severity`. `GET /payouts` filters by
`status` (`matched`, `explained`, `amount_mismatch`, `missing`, `unexpected`) and `currency`.
An unknown value gets a 422 that lists the allowed values. Both endpoints return the entries
of `report.json` for the latest run.

## How it works

`recon run` reads the three exports and stores each fact under its own identity (event id,
order id, bank line), so repeats are ignored. It then rebuilds the report from what the
database holds. The reconciliation itself is plain Python with no I/O:

1. Orders against the processor: one function per rule, in `src/recon/checks.py`.
2. The processor against the bank: expected daily payouts per currency against the
   statement, in `src/recon/payouts.py`.

Money is integer minor units throughout, and fees are rounded half-up in one place. Payouts
are grouped by the UTC day of the processor's timestamp. The business rules (fees, time zones,
payout lag) live in `src/recon/config.py`.

| Folder | Contents |
|--------|----------|
| `src/recon/` | The package: parse, ledger, checks, payouts, reconcile, render, db, cli, api |
| `tests/` | pytest: unit, acceptance (the 17 findings), database and API tests |
| `data/` | The three exports, as received |
| `docs/` | arc42, C4 diagrams, decision records, requirements traceability |
