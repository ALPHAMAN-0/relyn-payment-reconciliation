# C4 Level 1: System Context, Harbourline Reconciliation Service

The service as one box: who uses it, and which systems produce the three exports it reads.
The service never calls those systems; it reads files exported from them.

```mermaid
flowchart TB
    fin(["<b>Finance Lead</b><br/>[Person]<br/>Reads REPORT.md and acts on each discrepancy"])
    eng(["<b>Engineer</b><br/>[Person]<br/>Runs the reconciliation and queries the results"])
    svc["<b>Harbourline Reconciliation Service</b><br/>[Software System]<br/>Reconciles orders, processor events and bank payouts"]
    app["<b>Booking Application</b><br/>[External System]<br/>Harbourline's booking platform and its order database"]
    psp["<b>Payment Processor</b><br/>[External System]<br/>Takes card payments and sends webhook events"]
    bank["<b>Bank</b><br/>[External System]<br/>Receives the processor's daily payouts"]

    eng -->|"Runs recon run and calls the API using<br/>[CLI, JSON/HTTP]"| svc
    svc -->|"Writes REPORT.md for<br/>[Markdown file]"| fin
    app -->|"Provides orders.csv<br/>[CSV export]"| svc
    psp -->|"Provides stripe_events.jsonl<br/>[JSON Lines export of webhooks]"| svc
    bank -->|"Provides bank_settlements.csv<br/>[CSV statement export]"| svc

    classDef c4person fill:#08427b,stroke:#052e56,color:#ffffff
    classDef c4system fill:#1168bd,stroke:#0b4884,color:#ffffff
    classDef c4external fill:#999999,stroke:#6b6b6b,color:#ffffff
    class fin,eng c4person
    class svc c4system
    class app,psp,bank c4external
```

## Elements

| Element | Type | Technology | Responsibility |
|---------|------|------------|----------------|
| Finance Lead | Person | - | Harbourline's finance lead; reads `REPORT.md`, not an engineer |
| Engineer | Person | - | Runs `recon run` or `docker compose up`, reads `report.json` and the API |
| Harbourline Reconciliation Service | Software System | Python 3.13, PostgreSQL 17 | Finds every discrepancy and the money involved per currency |
| Booking Application | External System | Unknown (exports only) | Source of `data/orders.csv`; its server runs in Europe/Dublin time |
| Payment Processor | External System | Stripe-style webhooks | Source of `data/stripe_events.jsonl`; delivers at least once, not in order |
| Bank | External System | Irish bank statement | Source of `data/bank_settlements.csv`, payout lines only |

## Relationships

| From | To | Description | Protocol / technology |
|------|----|-------------|-----------------------|
| Engineer | Harbourline Reconciliation Service | Runs the reconciliation; queries results | CLI, JSON over HTTP |
| Harbourline Reconciliation Service | Finance Lead | Writes the plain-language report | Markdown file |
| Booking Application | Harbourline Reconciliation Service | Orders export | CSV file |
| Payment Processor | Harbourline Reconciliation Service | Webhook events export | JSON Lines file |
| Bank | Harbourline Reconciliation Service | Statement export, payout lines | CSV file |

**Evidence:** `BRIEF.md`, `data/orders.csv`, `data/stripe_events.jsonl`, `data/bank_settlements.csv`, `src/recon/cli.py`, `src/recon/api.py`
