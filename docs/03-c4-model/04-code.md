# C4 Level 4: Code, the domain model

The records the reconciliation works with, from `src/recon/model.py` and
`src/recon/payouts.py`. Money fields are integers in minor units; times are UTC.

```mermaid
classDiagram
    class Order {
        +str order_id
        +str currency
        +int amount
        +str status
        +int refunded
        +str payment_ref
        +datetime updated_at
    }
    class Charge {
        +str charge_id
        +str payment_intent
        +str order_ref
        +int amount
        +int fee
        +bool succeeded
        +datetime created
    }
    class Refund {
        +str refund_id
        +str charge_id
        +int amount
        +int charge_refunded_total
        +datetime created
    }
    class Dispute {
        +str dispute_id
        +str charge_id
        +int amount
        +int fee
        +str reason
    }
    class BankLine {
        +date value_date
        +str reference
        +str currency
        +int amount
        +int occurrence
    }
    class ExpectedPayout {
        +str currency
        +date activity_date
        +date value_date
        +int amount
    }
    class PayoutMatch {
        +str status
        +int expected
        +int bank_amount
        +str explained_by
    }
    class Finding {
        +str type
        +str key
        +str currency
        +int amount
        +list evidence
        +list refs
    }
    class Exposure {
        +str currency
        +str category
        +int amount
    }
    Order "1" --> "*" Charge : paid by
    Charge "1" --> "*" Refund : refunded by
    Charge "1" --> "*" Dispute : disputed by
    ExpectedPayout "1" --> "*" Charge : nets
    PayoutMatch "1" --> "0..1" ExpectedPayout : expected
    PayoutMatch "1" --> "*" BankLine : received as
    Finding "1" *-- "1..*" Exposure : money at stake
```

## Elements

| Element | Type | Technology | Responsibility |
|---------|------|------------|----------------|
| Order | Class | frozen dataclass | One order row, the newest `updated_at` kept |
| Charge, Refund, Dispute | Class | frozen dataclass | Processor activity rebuilt from the webhook events |
| BankLine | Class | frozen dataclass | One statement line; `occurrence` counts exact repeats |
| ExpectedPayout | Class | frozen dataclass | What one currency's activity on one UTC day should pay out |
| PayoutMatch | Class | frozen dataclass | An expected payout paired with what the bank received |
| Finding | Class | frozen dataclass | One discrepancy: type, ids, amount, evidence, exposure |
| Exposure | Class | frozen dataclass | Money at stake in one currency and one category |

## Relationships

| From | To | Description | Protocol / technology |
|------|----|-------------|-----------------------|
| Order | Charge | Linked by payment intent, else by cleaned `metadata.order_id` | `ledger.link` |
| Charge | Refund, Dispute | Keyed by the charge id | `ledger.build_ledger` |
| ExpectedPayout | Charge, Refund, Dispute | Sums one currency's activity on one UTC day | `payouts.expected_payouts` |
| PayoutMatch | ExpectedPayout, BankLine | Pairs them by currency, value date and exact amount | `payouts.match_payouts` |
| Finding | Exposure | Each money movement counted in exactly one finding | `findings.new_finding` |

**Evidence:** `src/recon/model.py`, `src/recon/payouts.py`, `src/recon/ledger.py`
