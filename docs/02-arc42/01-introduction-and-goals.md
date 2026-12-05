# 1. Introduction and goals

Why the service exists, what it must do, and which qualities matter most.

## Requirements overview

Harbourline is a booking platform in Dublin that sells in EUR, GBP, USD and JPY. Its Finance
Lead cannot make the books agree with the bank for a two-week period and has sent three
exports. The Harbourline Reconciliation Service works out what is wrong, how much money is
involved and what to do about each case (`BRIEF.md`).

Key features:

- Reads the three exports as they are: `orders.csv` from the Booking Application,
  `stripe_events.jsonl` from the Payment Processor and `bank_settlements.csv` from the Bank.
- Explains every order by the processor's charges, refunds and disputes, and every processor
  event by an order.
- Works out the payout the processor owes for each currency and UTC day, and matches it
  against the bank statement in both directions.
- Checks every processor fee against the contracted rate.
- Reports each discrepancy with its type, the IDs involved, currency, amount, evidence and
  recommended action, and leaves out data that only looks wrong.
- Totals the money at stake per currency, split into cash at risk and records to correct.
- Runs end to end with one command and writes `REPORT.md` for the Finance Lead and
  `report.json` for machines.
- Gives the same result however many times the same files are fed in.
- Serves the latest results over a small read-only REST API.

Every requirement, with its design, code and tests, is in the [RTM](../05-rtm/README.md).

## Quality goals

| Priority | Quality goal | Motivation |
|----------|--------------|------------|
| 1 | **Functional suitability:** every real discrepancy is reported with its exact amount, and nothing clean is reported | The brief counts missed discrepancies and false alarms against the result: a false alarm "wastes a finance team's day". NFR-01 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| 2 | **Reliability:** the same facts always give the same report, byte for byte | The brief requires idempotent ingestion: running twice, or feeding the same events file twice, must not change the result. NFR-02 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| 3 | **Usability:** the Finance Lead can act on `REPORT.md` without calling an engineer | The brief: `REPORT.md` is written for the Finance Lead, who is not an engineer. NFR-09 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| 4 | **Maintainability:** a business rule can be changed and tested quickly | A requirement will be changed live in the review call, and the brief asks for tests of the logic most likely to be wrong. NFR-04 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| 5 | **Security:** nothing secret in the repository, nothing reachable from another machine | The data is payment data, and the database runs without a password (inferred). NFR-05, NFR-07 ([RTM](../05-rtm/README.md#non-functional-requirements)) |

## Stakeholders

| Role | Expectation |
|------|-------------|
| Finance Lead (Harbourline) | Learns from `REPORT.md` alone what is wrong, how much money is involved per currency, and what to do first |
| Engineer on the account | Runs everything with one command, can rerun it safely, and can query the results |
| Reviewers at Relyn | Correct findings, visible judgement, sound money handling and idempotency, readable and tested code, and a requirement change made live |

**Evidence:** `BRIEF.md`, `src/recon/`, `tests/`
