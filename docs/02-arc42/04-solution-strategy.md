# 4. Solution strategy

The few ideas that shape the whole design, and where each one was decided.

| Goal or problem | Approach | Decision |
|-----------------|----------|----------|
| Easy to test, explain and change live | A pure, deterministic core (parse, ledger, checks, payouts, reconcile, render) inside thin shells: the CLI, the Store and the API. The core never reads the clock, the network or the database | No ADR; see [§5](05-building-block-view.md) |
| Exact money (NFR-01) | Integer minor units from parsing to output. Contract fees use `Decimal` and are rounded half-up in one function. JSON carries amounts as exact strings | [ADR-0002](../04-adr/0002-store-money-as-integer-minor-units.md) |
| The right payout day (NFR-03) | Order times are converted from Europe/Dublin to UTC when parsed. Activity is grouped by the UTC day of the processor timestamp. The value date is two calendar days later | [ADR-0003](../04-adr/0003-group-payouts-by-utc-day.md) |
| Idempotent ingestion (FR-10) | Each fact is keyed on its own identity in PostgreSQL (`ON CONFLICT`). The same rules are applied in memory. The report is rebuilt from the stored facts | [ADR-0004](../04-adr/0004-key-ingestion-on-natural-identities.md) |
| A fee overcharge must not also look like a payout gap | Expected payouts subtract the fee the processor actually took. The fee check reports each difference from the contract once | [ADR-0005](../04-adr/0005-expect-payouts-with-the-fee-actually-taken.md) |
| Exposure is never counted twice | Each money movement belongs to exactly one finding. A short payout caused by a lost refund notification is one finding, not two | [ADR-0006](../04-adr/0006-one-finding-per-money-movement.md) |
| The same report every time (NFR-02) | Everything is sorted by its own key. `report.json` contains no wall-clock time and no run counters | No ADR; `src/recon/reconcile.py`, `src/recon/render.py` |
| Wording a non-engineer can act on (NFR-09) | Titles, priorities, money categories and actions live in one catalogue, apart from the rules. `REPORT.md` is always generated, never edited by hand | No ADR; `src/recon/findings.py`, `src/recon/render.py` |
| Rules that may change | The fee table, currency exponents, time zones and payout lag live in one `Settings` value that every rule receives | No ADR; `src/recon/config.py` |
| One command for reviewers | Docker Compose runs PostgreSQL, a one-shot reconcile job and the API; `make` wraps the commands | No ADR; see [§7](07-deployment-view.md) |

**Evidence:** `src/recon/`, `docs/04-adr/`, `docker-compose.yml`, `Makefile`
