---
status: accepted
date: 2026-12-06
decision-makers: project maintainers
---

# Store money as integer minor units and round fees half-up in one place

## Context and Problem Statement

The three exports write money three ways: the bank writes `"3,118.65"` with a thousands
separator, orders write JPY as `3000.00` although the yen has no minor unit, and webhooks
use integer minor units. Contract fees are a percentage plus a fixed part, rounded half-up
to the minor unit. On this data 243 fees land exactly on half a minor unit, where floats and
banker's rounding come out one minor unit low. How should the code hold and round money?

## Decision Drivers

* Sums over hundreds of events must be exact, and a payout must match the bank to the cent.
* Fees must round half-up, as the contract says.
* JPY has no decimals; EUR, GBP and USD have two.
* JSON readers must never receive a float.

## Considered Options

* Integer minor units everywhere; `Decimal` only inside the fee calculation; `bigint` in PostgreSQL
* `Decimal` major units everywhere; `numeric(12,2)` in PostgreSQL
* Python `float`

## Decision Outcome

Chosen option: "Integer minor units everywhere", because sums and comparisons are then
plain integer arithmetic, JPY needs nothing beyond its exponent, and the only rounding in
the system happens in one function, `money.contract_fee`.

### Consequences

* Good, because every comparison is exact: the EUR payout for 1 Apr is short by exactly 15000 cents.
* Good, because rounding lives in one place, so a fee change touches one function.
* Bad, because every boundary must convert with the currency's exponent. `money.to_minor`
  refuses impossible amounts (`3000.50` JPY) so a wrong conversion fails loudly.
* Neutral, because the database uses `bigint`, not the more common `numeric(12,2)`, to
  store exactly what the code holds, JPY included.

### Confirmation

`tests/test_money.py` pins the half-up cases (EUR 99.00 gives a fee of 1.74, GBP 79.00
gives 1.39) and the parsing of every export format. `tests/test_render.py` checks that the
JSON contains no floats and that amounts are exact decimal strings. `src/recon/money.py` is
the only module that rounds.

## Pros and Cons of the Options

### `Decimal` major units everywhere

* Good, because amounts read like the exports.
* Bad, because every sum must carry a context and quantise, and JPY still needs its own scale.

### Python `float`

* Bad, because 1.385 is stored as 1.38499…, so GBP 79.00 rounds to a fee of 1.38, not 1.39.

## More Information

Recorded on 2026-12-06, the day the decision was made. Evidence: `src/recon/money.py`,
`src/recon/config.py`, `src/recon/schema.sql`, `tests/test_money.py`.
