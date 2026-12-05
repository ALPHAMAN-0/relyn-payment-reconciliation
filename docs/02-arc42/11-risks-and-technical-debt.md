# 11. Risks and technical debt

Known weaknesses, the most important first.

| ID | Risk or debt | Evidence | Impact | Suggested mitigation |
|----|--------------|----------|--------|----------------------|
| R-01 | The database only grows. A corrected export adds to the stored facts instead of replacing them: a removed line stays, and a corrected event with the same id keeps its old content | `src/recon/db.py` (`ON CONFLICT DO NOTHING`, no deletes) | After a corrected export, the database report can differ from `--no-db` and show problems that are gone | Run `make reset` before loading a corrected export. Later, record which file each fact came from and replace a file's facts as a whole |
| R-02 | Linking is silent when the sources disagree: the payment intent wins over the order id in the metadata, and if two orders share a `payment_ref`, the last one wins | `src/recon/ledger.py` (`link`) | A wrongly linked charge could hide a finding or put it on the wrong order | Report conflicting links as a finding of their own |
| R-03 | An order's status is not compared with its refunded amount (inferred) | `src/recon/checks.py` | An order still marked `paid` after a full refund, in the books and at the processor, raises nothing | Add a check of the status against the refunded amount |
| R-04 | `REPORT.md` gives every finding its own entry | `src/recon/render.py` | At 100 times the volume, hundreds of entries would make the report unusable for the Finance Lead | Summarise by type and currency in `REPORT.md`; leave the full list to `report.json` and the API |
| R-05 | The API reads every result on each request, filters in Python, has no pagination, and opens one connection per request | `src/recon/api.py`, `src/recon/db.py` (`load_results`) | Slower answers and many connections as the results grow | Filter in SQL (the `type`, `severity`, `currency` and `status` columns exist), add cursor pagination and a connection pool |
| R-06 | A run reconciles every stored fact in one process and one transaction | `src/recon/db.py` (`load_facts`), `src/recon/cli.py` | Memory use and run time grow with every period kept in the database | Reconcile one period at a time, and keep facts per period |
| R-07 | The API has no login, and the database trusts every connection | `docker-compose.yml` | Safe only while both stay on one machine | Before any shared deployment: a database password from a secret store, TLS, and a login for the API |
| R-08 | No continuous integration: tests, lint and the secret scan run by hand | The repository has no CI workflow | A change can be pushed without its tests passing | A CI workflow that runs `make lint`, `make test` and the database tests |
| R-09 | No migrations: the schema is `CREATE TABLE IF NOT EXISTS` | `src/recon/schema.sql` | A changed column is not applied to an existing database | `make reset` for now; numbered migration files once the schema changes |
| R-10 | An unknown currency stops the whole run | `src/recon/money.py`, `tests/test_money.py` | One new currency in an export blocks the report until `Settings` knows it | Deliberate: stopping beats guessing an exponent or a fee. Add the currency to `Settings` |

**Evidence:** `src/recon/`, `docker-compose.yml`, `Makefile`
