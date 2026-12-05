---
status: accepted
date: 2026-12-06
decision-makers: project maintainers
---

# Make ingestion idempotent by keying each fact on its own identity

## Context and Problem Statement

Webhooks are delivered at least once and out of order; the events file holds 4 repeated
deliveries. The brief requires that running twice, or feeding the same events file twice,
does not change the result. The bank statement also lists one transfer twice, which is a
finding, not noise. Orders may be exported again with newer statuses. How do we store the
facts so that repeats change nothing but real repeats stay visible?

## Decision Drivers

* Same files in, same result out, however often and in whatever order they arrive.
* A line the bank really lists twice must survive as two lines.
* The database run and the in-memory run must give the same report.

## Considered Options

* Natural keys: the event id; the order id, keeping the newest `updated_at`; the bank line by date, reference, currency, amount and occurrence
* A hash of each raw line as its key
* A table of imported files, skipping a file seen before

## Decision Outcome

Chosen option: "Natural keys", because each key is the identity the source system itself
uses. Duplicates collapse however they arrive (the same file twice, two files concatenated,
a webhook delivered again), while the statement's repeated transfer is kept as occurrence 2.

### Consequences

* Good, because a second ingestion inserts nothing: the database keeps 420 orders, 424 events and 50 bank lines.
* Good, because the in-memory path applies the same three rules (`latest_orders`,
  `unique_events`, `unique_bank_lines` in `src/recon/reconcile.py`). The report is rebuilt
  from what the database holds, and it is byte-identical to the `--no-db` report.
* Bad, because an order row carrying an older `updated_at` than the stored one is ignored without a message.
* Bad, because results are replaced on every run, so there is no history of earlier runs.

### Confirmation

`tests/test_db.py` ingests everything twice and checks the counts, checks that an older
order row never overwrites a newer one, and runs `recon run` through PostgreSQL twice
expecting identical files. `tests/test_cli.py` and `tests/test_render.py` feed the events
file twice and expect identical bytes.

## Pros and Cons of the Options

### A hash of each raw line

* Good, because it needs no knowledge of the formats.
* Bad, because the same event re-delivered with different whitespace or key order would be stored twice.

### A table of imported files

* Good, because it is simple.
* Bad, because a file that overlaps an earlier one, or a webhook re-delivered in a new
  file, would be counted twice.

## More Information

Recorded on 2026-12-06, the day the decision was made. Evidence: `src/recon/schema.sql`,
`src/recon/db.py`, `src/recon/reconcile.py`, `src/recon/parse.py`, `tests/test_db.py`.
