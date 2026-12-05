# Architecture Decision Records

This folder records the significant technical decisions of the Harbourline reconciliation
service in the [MADR](https://adr.github.io/madr/) format: one file per decision, numbered,
never deleted.

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| [0001](0001-use-markdown-architectural-decision-records.md) | Use Markdown Architectural Decision Records | accepted | 2026-12-06 |
| [0002](0002-store-money-as-integer-minor-units.md) | Store money as integer minor units and round fees half-up in one place | accepted | 2026-12-06 |
| [0003](0003-group-payouts-by-utc-day.md) | Group payouts by the UTC day of the processor timestamp | accepted | 2026-12-06 |
| [0004](0004-key-ingestion-on-natural-identities.md) | Make ingestion idempotent by keying each fact on its own identity | accepted | 2026-12-06 |
| [0005](0005-expect-payouts-with-the-fee-actually-taken.md) | Compute expected payouts with the fee the processor actually took | accepted | 2026-12-06 |
| [0006](0006-one-finding-per-money-movement.md) | Report each money movement in exactly one finding | accepted | 2026-12-06 |

## Adding a decision

1. Copy [template.md](template.md) to the next free number: `NNNN-short-title.md`.
2. Fill it in with `status: proposed` and open a pull request with the code change.
3. Set `status: accepted` when the pull request is merged, and add a row to this table and to
   [arc42 §9](../02-arc42/09-architecture-decisions.md).
4. To change an accepted decision, write a new ADR and set the old one to
   `superseded by ADR-NNNN`. Do not edit the old ADR's content.
