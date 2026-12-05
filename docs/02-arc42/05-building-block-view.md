# 5. Building block view

The parts of the service and what each one is responsible for.

## Level 1: the whole system

The service is one Python package, `recon`, used in two ways: as the Reconcile Job
(`recon run`) and as the API Server (`uvicorn recon.api:app`). PostgreSQL holds the facts and
the latest results. Diagram: [C4 Level 2](../03-c4-model/02-container.md).

| Building block | Responsibility | Source path |
|----------------|----------------|-------------|
| Export Files | The three exports as received | `data/` |
| Reconcile Job | Reads, stores, reconciles and reports, once per run | `src/recon/cli.py` and the core modules in `src/recon/` |
| Database | The facts as received, and the latest run's results | `src/recon/schema.sql` |
| Report Files | `REPORT.md` for the Finance Lead, `report.json` for machines | `REPORT.md`, `report.json` |
| API Server | Read-only access to the latest results | `src/recon/api.py` |

## Level 2: inside the Reconcile Job

Diagram: [C4 Level 3, Reconcile Job](../03-c4-model/03-component.md#reconcile-job).

| Building block | Responsibility | Source path |
|----------------|----------------|-------------|
| CLI | Options, logging, the run lock and transaction, error messages, writing both files | `src/recon/cli.py` |
| Parser | Exports to typed records: Dublin times to UTC, amounts to minor units, repeated bank lines numbered | `src/recon/parse.py`, `src/recon/money.py` |
| Settings | Fee table, currency exponents, time zones, payout lag | `src/recon/config.py` |
| Store | Idempotent ingestion, `load_facts`, `save_results`, `load_results`, `exclusive_run` | `src/recon/db.py`, `src/recon/schema.sql` |
| Reconciler | Removes repeated input, runs both steps, sorts the findings, totals the exposure | `src/recon/reconcile.py`, `src/recon/checked.py` |
| Ledger | One record per charge, refund and dispute, linked to its order | `src/recon/ledger.py` |
| Order Checks | One function per rule, order against processor; the fee and unmatched-activity checks | `src/recon/checks.py` |
| Payout Matcher | Expected payouts, bank matching, explaining gaps, payout findings | `src/recon/payouts.py` |
| Finding Catalogue | Title, priority, money category and action for each finding type | `src/recon/findings.py` |
| Renderer | `report.json` and `REPORT.md` | `src/recon/render.py` |

## Level 2: inside the API Server

Diagram: [C4 Level 3, API Server](../03-c4-model/03-component.md#api-server).

| Building block | Responsibility | Source path |
|----------------|----------------|-------------|
| API Routes | `GET /health`, `GET /discrepancies`, `GET /payouts`; checks filter values; 503 when there is nothing to read | `src/recon/api.py` |
| Store | `load_results`, from the same module the Reconcile Job uses | `src/recon/db.py` |

## Important interfaces

| Interface | Between | What it guarantees |
|-----------|---------|--------------------|
| `reconcile(orders, events, bank, settings) -> Report` | CLI and the core | The only way into the core. The CLI calls it with records from the files (`--no-db`) or from the Database, and both give the same report |
| `Order`, `Event`, `BankLine` and the other records | All blocks | Frozen dataclasses in `src/recon/model.py`; amounts are integers in minor units and times are UTC |
| `finding_to_dict`, `payout_to_dict` | Renderer, Store, API Routes | One JSON shape per discrepancy and payout, so the API returns exactly the entries of `report.json` |
| `TYPES` | Order Checks, Payout Matcher, Renderer, Store, API Routes | The finding types with their priority, category and wording; the API's `type` filter accepts only these |

**Evidence:** `src/recon/`, `docker-compose.yml`
