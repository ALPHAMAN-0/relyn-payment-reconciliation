---
status: accepted
date: 2026-12-06
decision-makers: project maintainers
---

# Compute expected payouts with the fee the processor actually took

## Context and Problem Statement

Every charge event carries the fee the processor took. On 26 Mar three EUR charges were
billed 2.9% + 0.25 instead of the contracted 1.5% + 0.25, EUR 10.00 too much in total. If
expected payouts used the contract fee, the EUR payout for that day would look EUR 10.00
short as well, and the same ten euros would be reported twice. Which fee should the
expected payout use?

## Decision Drivers

* Each problem should be reported once, with its money counted once.
* The payout check should answer one question: did the money the processor sent arrive?

## Considered Options

* The fee the processor actually took, with fees checked against the contract separately
* The contract fee

## Decision Outcome

Chosen option: "The fee the processor actually took", because the payout check then
compares the bank with the processor, and the fee check compares the processor with the
contract. Each check has one job, and the overcharge appears once.

### Consequences

* Good, because the EUR payout for 26 Mar matches the bank, and the overcharge appears as
  three `fee_above_contract` findings, EUR 10.00 to claim back.
* Bad, because a wrong fee is caught by the fee check alone, never by the payout check.

### Confirmation

`tests/test_payouts.py` checks that an expected payout nets the fees taken, refunds and
disputes. `tests/test_acceptance.py` checks the status of all 50 payouts and the three fee
findings.

## Pros and Cons of the Options

### The contract fee

* Good, because it shows what the payout should have been.
* Bad, because one overcharge becomes two findings and its amount is counted twice in the exposure.

## More Information

Recorded on 2026-12-06, the day the decision was made. Evidence:
`src/recon/payouts.py` (`expected_payouts`), `src/recon/checks.py` (`check_fees`),
`tests/test_payouts.py`.
