# Decisions

## Assumptions

- **A payout covers one UTC day** of processor timestamps and reaches the bank two calendar
  days later, weekends included. Order times are Dublin local time, converted to UTC.
- **Expected payouts use the fee the processor actually took.** A fee above the contract is
  reported once, as a fee finding, and not again as a short payout.
- **Each money movement is counted in exactly one finding**, so no total counts anything
  twice. ORD-100226's refund has no event, but the EUR payout for 1 April is short by exactly
  EUR 150.00. So the refund went out and only its notification was lost. That is one finding.
- **A refund the books do not record pays back money charged beyond the order first**: a
  duplicate charge, then an overcharge. Only the rest counts as "missing from the books".
- **Activity links to orders by payment intent first**, then by the metadata order id,
  trimmed and upper-cased. Test-mode events are ignored. No currency conversion.
- **The repeated bank line TRF0566107079 (GBP 492.23) is cash at risk** until the bank says
  whether it really credited twice. If it is only an export glitch, it is a records fix.

## What I chose not to build

Live connections to the processor or the bank: the service reads exports. No API logins (it
listens on 127.0.0.1 only), no pagination, no schema migrations, no CI. Nothing moves money
or edits the books: the report recommends, people act.

## What I am least sure about

1. **The repeated bank line**: an export glitch or a real double credit. Only the bank knows.
2. **Three EUR fees on 26 March at about 2.9% + 0.25** instead of 1.5% + 0.25: a processor
   error, or a contract change that day.
3. **ORD-100152**, a GBP 85.00 order charged EUR 85.00: I report a records fix in both
   currencies and leave the price to a talk with the customer. Who gained or lost depends
   on the exchange rate, which the service does not apply.
4. **The database never forgets a fact.** After a corrected export, run `make reset` first,
   or lines removed from the export stay.

## What breaks first at 100x the volume

1. **REPORT.md**: about 1,700 entries instead of 17 is unreadable. It needs a summary by type
   and currency, with the detail in `report.json` or a spreadsheet.
2. **The API** loads every result per request and filters in Python, without paging. Filter
   in SQL and page with cursors.
3. **The run** reconciles every stored fact in memory in one transaction and inserts rows one
   at a time. Load with `COPY` and reconcile one period at a time.

The matching itself is linear and would cope.

## Unfinished

- **`make run` has not been run end to end on my machine.** Docker stopped starting new
  containers while macOS waited for permission to read the Downloads folder, where the project
  lives. Every part has run without Compose: 208 tests on the host against a PostgreSQL 17
  container, `recon run` with and without the database, and the API under uvicorn.
