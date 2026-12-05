# 9. Architecture decisions

The decisions are recorded as MADR files in [docs/04-adr](../04-adr/README.md); this table
lists every one of them.

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| [ADR-0001](../04-adr/0001-use-markdown-architectural-decision-records.md) | Use Markdown Architectural Decision Records | accepted | 2026-12-06 |
| [ADR-0002](../04-adr/0002-store-money-as-integer-minor-units.md) | Store money as integer minor units and round fees half-up in one place | accepted | 2026-12-06 |
| [ADR-0003](../04-adr/0003-group-payouts-by-utc-day.md) | Group payouts by the UTC day of the processor timestamp | accepted | 2026-12-06 |
| [ADR-0004](../04-adr/0004-key-ingestion-on-natural-identities.md) | Make ingestion idempotent by keying each fact on its own identity | accepted | 2026-12-06 |
| [ADR-0005](../04-adr/0005-expect-payouts-with-the-fee-actually-taken.md) | Compute expected payouts with the fee the processor actually took | accepted | 2026-12-06 |
| [ADR-0006](../04-adr/0006-one-finding-per-money-movement.md) | Report each money movement in exactly one finding | accepted | 2026-12-06 |

**Evidence:** `docs/04-adr/`
