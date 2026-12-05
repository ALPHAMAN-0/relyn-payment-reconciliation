---
status: accepted
date: 2026-12-06
decision-makers: project maintainers
---

# Report each money movement in exactly one finding

## Context and Problem Statement

Some problems show up in two places. For order ORD-100226 the books record a EUR 150.00
refund that no webhook reported, and the EUR payout for 1 Apr reached the bank exactly
EUR 150.00 short. Reported separately, these two symptoms would count the same 150 euros
twice in the exposure and send the finance lead after two problems that are one. When
should two symptoms become one finding?

## Decision Drivers

* Exposure totals per currency must add up, with no amount counted twice.
* A wrong link is worse than no link: it would hide a real problem.

## Considered Options

* One finding per money movement; merge two symptoms only on an exact, unambiguous match
* Report every symptom separately and let the reader connect them
* Link symptoms by tolerance (a similar amount, a nearby day)

## Decision Outcome

Chosen option: "One finding per money movement, merged only on an exact, unambiguous match",
because the totals then add up and nothing is linked by guesswork. A short payout explains
an unrecorded refund only when exactly one candidate has the same currency, the exact amount
and the same UTC day. The two then become one `refund_event_missing` finding, and the
payout is marked `explained`.

### Consequences

* Good, because no amount is counted twice. The 150 euros count as a record to correct,
  not cash at risk, because the bank proves the refund went out.
* Good, because a near miss stays as separate findings: two candidates, another amount or
  another day explain nothing.
* Bad, because a gap caused by two lost refunds on the same day is not explained automatically.
* Neutral, because a finding can carry exposure in two currencies: the order charged in the
  wrong currency (ORD-100152) needs both books corrected, and there is no FX conversion.

### Confirmation

`tests/test_payouts.py` checks the exact match and the three near misses that must not
match. `tests/test_acceptance.py` checks the EUR payout for 1 Apr and the exposure totals per
currency and category.

## Pros and Cons of the Options

### Report every symptom separately

* Good, because it needs no linking logic.
* Bad, because the EUR exposure would grow by 150 euros of cash at risk that is not at risk.

### Link by tolerance

* Bad, because on two weeks of data a near amount or a nearby day matches by chance, and
  a false link hides a real problem.

## More Information

Recorded on 2026-12-06, the day the decision was made. Evidence: `src/recon/payouts.py`
(`explain_gaps`), `src/recon/findings.py` (categories), `src/recon/reconcile.py`
(`exposure_by_currency`), `tests/test_payouts.py`.
