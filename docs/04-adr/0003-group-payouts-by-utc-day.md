---
status: accepted
date: 2026-12-06
decision-makers: project maintainers
---

# Group payouts by the UTC day of the processor timestamp

## Context and Problem Statement

The brief says a payout covers all activity the processor timestamped within one UTC
calendar day, and reaches the bank two calendar days later. Order times in `orders.csv`,
however, are Europe/Dublin wall-clock times, and Dublin moves to summer time on 29 Mar 2026,
inside the period. A charge at 23:30 UTC after that date is 00:30 the next day in Dublin.
Which day does each charge, refund and dispute belong to?

## Decision Drivers

* The payout rule in the brief.
* Every expected payout should match a bank line to the cent.
* The result must not depend on the time zone of the machine that runs it.

## Considered Options

* The UTC day of the event's `created` time; value date two calendar days later
* The Dublin day, the time zone of Harbourline's books
* The day of the order's own timestamp

## Decision Outcome

Chosen option: "The UTC day of the event's `created` time", because it is the rule the
brief states and the bank confirms it: 48 of the 50 expected payouts match a bank line to
the cent, and the other two are real findings.

### Consequences

* Good, because charges late in the evening land on the payout that really contains them.
* Good, because the time zone and the lag are settings (`Settings.payout_tz`,
  `Settings.payout_lag_days`) used only by `activity_date`, `settle_date` and
  `activity_for` in `src/recon/payouts.py`, so a rule change touches three small functions.
* Bad, because the finance team thinks in Dublin days, so `REPORT.md` labels payout days
  "(UTC)" where it matters.
* Neutral, because value dates fall on weekends: the lag counts calendar days.

### Confirmation

`tests/test_payouts.py` checks that the activity day is the UTC day, not the Dublin day, and
that a payout reaches the bank two calendar days later even over a weekend.
`tests/test_render.py` runs the whole reconciliation under another machine time zone and
expects identical bytes.

## Pros and Cons of the Options

### The Dublin day

* Good, because it matches how the books are kept.
* Bad, because the late-evening charges after 29 Mar would move to the next payout, so
  two payouts would no longer match the bank.

### The day of the order's timestamp

* Bad, because an order and its charge can be minutes or days apart (retries, refunds),
  and only the processor's timestamp decides the payout.

## More Information

Recorded on 2026-12-06, the day the decision was made. Evidence: `src/recon/payouts.py`,
`src/recon/parse.py`, `src/recon/config.py`, `tests/test_payouts.py`.
