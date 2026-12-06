# Requirements Traceability Matrix

The requirements below come from the brief (`BRIEF.md`) and, where marked, from behaviour the
code clearly implements. They were traced on 2026-12-06 against commit `8bf4c6c`.

**Status legend:** `Implemented` (code exists and does what the requirement says) ·
`Partial` (some of it exists) · `Not implemented` (stated but missing in code) ·
`Unverified` (code exists, but reading it cannot tell whether it works) · `Removed`
(dropped, kept for history).

## Functional requirements

| ID | Requirement | Source | Design | Implementation | Verification | Status |
|----|-------------|--------|--------|----------------|--------------|--------|
| FR-01 | Reads the three exports in their own formats: orders with Dublin local times and decimal amounts, processor events as JSON Lines, the bank statement with day-first dates and thousands separators | `BRIEF.md` | [§3 Technical context](../02-arc42/03-context-and-scope.md#technical-context), [§8 Time](../02-arc42/08-crosscutting-concepts.md#time) | `src/recon/parse.py`, `src/recon/money.py` | `tests/test_parse.py`, `tests/test_money.py` | Implemented |
| FR-02 | Every order is explained by processor events: money taken for an unpaid order, a paid order with no money, duplicate charges, a wrong amount or currency, refunds missing on either side, and disputes are reported | `BRIEF.md` | [§6 The two reconciliation steps](../02-arc42/06-runtime-view.md#the-two-reconciliation-steps), [C4 Level 3](../03-c4-model/03-component.md#reconcile-job) | `src/recon/checks.py`, `src/recon/ledger.py` | `tests/test_checks.py`, `tests/test_ledger.py`, `tests/test_acceptance.py` | Implemented |
| FR-03 | Every processor event is explained by an order: charges, refunds and disputes that match no order are reported | `BRIEF.md` | [§6 The two reconciliation steps](../02-arc42/06-runtime-view.md#the-two-reconciliation-steps) | `src/recon/checks.py`, `src/recon/ledger.py` | `tests/test_checks.py`, `tests/test_ledger.py` | Implemented |
| FR-04 | Every expected payout (per currency and UTC day, net of fees, refunds and disputes) matches a bank line, and every bank line an expected payout; missing, wrong, repeated and unexpected lines are reported | `BRIEF.md` | [§6 The two reconciliation steps](../02-arc42/06-runtime-view.md#the-two-reconciliation-steps), [ADR-0003](../04-adr/0003-group-payouts-by-utc-day.md), [ADR-0005](../04-adr/0005-expect-payouts-with-the-fee-actually-taken.md) | `src/recon/payouts.py` | `tests/test_payouts.py`, `tests/test_acceptance.py` | Implemented |
| FR-05 | Every processor fee is checked against the contracted rate for its currency | `BRIEF.md` | [ADR-0002](../04-adr/0002-store-money-as-integer-minor-units.md), [ADR-0005](../04-adr/0005-expect-payouts-with-the-fee-actually-taken.md) | `src/recon/checks.py`, `src/recon/money.py`, `src/recon/config.py` | `tests/test_checks.py`, `tests/test_money.py` | Implemented |
| FR-06 | Each discrepancy has a type, the IDs involved, the currency and amount at stake, the evidence and a recommended action | `BRIEF.md` | [§8 Report wording](../02-arc42/08-crosscutting-concepts.md#report-wording) | `src/recon/findings.py`, `src/recon/render.py` | `tests/test_render.py`, `tests/test_acceptance.py` | Implemented |
| FR-07 | Total exposure per currency, by category, with cash at risk shown apart from records to correct, and no currency conversion | `BRIEF.md` | [ADR-0006](../04-adr/0006-one-finding-per-money-movement.md), [§8 Money](../02-arc42/08-crosscutting-concepts.md#money) | `src/recon/reconcile.py`, `src/recon/findings.py`, `src/recon/render.py` | `tests/test_acceptance.py`, `tests/test_render.py` | Implemented |
| FR-08 | One command runs everything end to end: `make run` (Docker Compose), or `recon run` | `BRIEF.md` | [§7 Build and run](../02-arc42/07-deployment-view.md#build-and-run), [C4 Deployment](../03-c4-model/05-deployment.md) | `Makefile`, `docker-compose.yml`, `Dockerfile`, `src/recon/cli.py` | `tests/test_cli.py` | Implemented |
| FR-09 | Each run writes `report.json` for machines and `REPORT.md` for people, from the same results | `BRIEF.md` | [§6 Reconcile through the database](../02-arc42/06-runtime-view.md#reconcile-through-the-database) | `src/recon/render.py`, `src/recon/cli.py` | `tests/test_render.py`, `tests/test_cli.py` | Implemented |
| FR-10 | Ingestion is idempotent: running twice, or feeding the same events file twice, does not change the result | `BRIEF.md` | [ADR-0004](../04-adr/0004-key-ingestion-on-natural-identities.md), [§8 Idempotency and deduplication](../02-arc42/08-crosscutting-concepts.md#idempotency-and-deduplication) | `src/recon/db.py`, `src/recon/schema.sql`, `src/recon/reconcile.py` | `tests/test_db.py`, `tests/test_cli.py`, `tests/test_render.py` | Implemented |
| FR-11 | A read-only REST API over the latest results: `GET /discrepancies` filtered by type, currency and priority, and `GET /payouts` filtered by status and currency | `BRIEF.md` (optional) | [§6 Query the API](../02-arc42/06-runtime-view.md#query-the-api), [C4 Level 3](../03-c4-model/03-component.md#api-server) | `src/recon/api.py`, `src/recon/db.py` | `tests/test_api.py` | Implemented |
| FR-12 | Data that only looks wrong is not reported: repeated and late webhooks, events out of order, order ids with odd case or spaces, declined cards retried successfully, unpaid orders with no payment, payouts on weekends | `BRIEF.md` | [§6 The two reconciliation steps](../02-arc42/06-runtime-view.md#the-two-reconciliation-steps) | `src/recon/ledger.py`, `src/recon/checks.py`, `src/recon/reconcile.py` | `tests/test_acceptance.py`, `tests/test_checks.py`, `tests/test_ledger.py` | Implemented |
| FR-13 | A short payout caused by a refund that the books record but no webhook reported is one finding, linked to its order and counted once | Inferred from code | [ADR-0006](../04-adr/0006-one-finding-per-money-movement.md), [§6 The two reconciliation steps](../02-arc42/06-runtime-view.md#the-two-reconciliation-steps) | `src/recon/payouts.py` | `tests/test_payouts.py`, `tests/test_acceptance.py` | Implemented |
| FR-14 | The reports list what was checked and found fine, with counts taken from the data | Inferred from code | [§8 Report wording](../02-arc42/08-crosscutting-concepts.md#report-wording) | `src/recon/checked.py`, `src/recon/render.py` | `tests/test_render.py` | Implemented |
| FR-15 | A refund the books do not record settles money charged beyond the order total first (an extra charge, then an overcharge); only the rest is reported as missing from the books | Inferred from code | [ADR-0006](../04-adr/0006-one-finding-per-money-movement.md) | `src/recon/checks.py` | `tests/test_checks.py` | Implemented |
| FR-16 | A day whose refunds and disputes outweigh its sales expects a debit; a missing debit is reported as records to correct, never as a missing payout | Inferred from code | [§6 The two reconciliation steps](../02-arc42/06-runtime-view.md#the-two-reconciliation-steps) | `src/recon/payouts.py`, `src/recon/findings.py` | `tests/test_payouts.py` | Implemented |

## Non-functional requirements

| ID | Requirement | Source | Design | Implementation | Verification | Status |
|----|-------------|--------|--------|----------------|--------------|--------|
| NFR-01 | Money is exact: integer minor units throughout, contract fees rounded half-up once, no floats in the output | `BRIEF.md` | [ADR-0002](../04-adr/0002-store-money-as-integer-minor-units.md), [§8 Money](../02-arc42/08-crosscutting-concepts.md#money) | `src/recon/money.py`, `src/recon/render.py`, `src/recon/schema.sql` | `tests/test_money.py`, `tests/test_render.py` | Implemented |
| NFR-02 | The same facts give byte-identical reports, whatever their arrival order, however often they are repeated, and whatever the machine's time zone | `BRIEF.md` | [§4](../02-arc42/04-solution-strategy.md), [ADR-0004](../04-adr/0004-key-ingestion-on-natural-identities.md) | `src/recon/reconcile.py`, `src/recon/render.py` | `tests/test_render.py`, `tests/test_cli.py`, `tests/test_db.py` | Implemented |
| NFR-03 | Times are read in the right zone: order times as Europe/Dublin, payout days as UTC, value dates two calendar days later | `BRIEF.md` | [ADR-0003](../04-adr/0003-group-payouts-by-utc-day.md), [§8 Time](../02-arc42/08-crosscutting-concepts.md#time) | `src/recon/parse.py`, `src/recon/payouts.py`, `src/recon/config.py` | `tests/test_parse.py`, `tests/test_payouts.py` | Implemented |
| NFR-04 | The logic most likely to be wrong has automated tests, and each business rule can be changed in one place | `BRIEF.md` | [§8 Testing approach](../02-arc42/08-crosscutting-concepts.md#testing-approach), [§8 Configuration](../02-arc42/08-crosscutting-concepts.md#configuration) | `src/recon/config.py`, `pyproject.toml` | `tests/` | Implemented |
| NFR-05 | The API and the database are reachable from this machine only, the API is read-only, and errors never reveal database details | Inferred from code | [§8 Security](../02-arc42/08-crosscutting-concepts.md#security), [§7 Infrastructure](../02-arc42/07-deployment-view.md#infrastructure) | `docker-compose.yml`, `src/recon/api.py` | `tests/test_api.py` | Implemented |
| NFR-06 | Bad input stops the run with one line naming the file and line or the event, writes no report and stores nothing | Inferred from code | [§6 A run that stops on bad data](../02-arc42/06-runtime-view.md#a-run-that-stops-on-bad-data), [§8 Input validation and error handling](../02-arc42/08-crosscutting-concepts.md#input-validation-and-error-handling) | `src/recon/parse.py`, `src/recon/ledger.py`, `src/recon/cli.py` | `tests/test_parse.py`, `tests/test_ledger.py`, `tests/test_cli.py`, `tests/test_db.py` | Implemented |
| NFR-07 | No secrets in the repository: no passwords, keys or `.env` files, and configuration only by environment variable name | Inferred from code | [§8 Security](../02-arc42/08-crosscutting-concepts.md#security) | `.gitignore`, `.dockerignore`, `docker-compose.yml` | None (no automated test) | Implemented |
| NFR-08 | Only one run works on the database at a time, so results are never mixed | Inferred from code | [§8 Persistence and transactions](../02-arc42/08-crosscutting-concepts.md#persistence-and-transactions) | `src/recon/db.py`, `src/recon/cli.py` | `tests/test_db.py` | Implemented |
| NFR-09 | A non-engineer can act on `REPORT.md`: the money at stake first, what to do first, one action per kind of problem, and the IDs to look up | `BRIEF.md` | [§8 Report wording](../02-arc42/08-crosscutting-concepts.md#report-wording), [§1 Quality goals](../02-arc42/01-introduction-and-goals.md#quality-goals) | `src/recon/render.py`, `src/recon/findings.py` | `tests/test_render.py` | Implemented |

## Coverage summary

| Measure | Count |
|---------|-------|
| Requirements | 25 (16 FR, 9 NFR) |
| With an automated test | 24 |
| Implemented / Partial / Not implemented / Unverified / Removed | 25 / 0 / 0 / 0 / 0 |

## Gaps

- **No automated test:** NFR-07. gitleaks is run by hand before each commit and push; nothing
  in the repository runs it.
- **Tested only in part:** FR-08: `tests/test_cli.py` covers `recon run`, but no automated test
  runs the Docker Compose path (`make run`); it was checked by hand on 2026-12-06. NFR-09: the
  tests check that the report has the sections and groupings a finance lead needs; whether it
  reads well is judged by people.
- **Stated but not implemented:** none.
- **Known limits:** the database only grows, linking is silent when sources disagree, and an
  order's status is not compared with its refunded amount
  ([arc42 §11](../02-arc42/11-risks-and-technical-debt.md)).
