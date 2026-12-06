# TDD evidence: payment reconciliation 0.1.0

What the tests prove, and the RED and GREEN commits that show each part was written test
first. Recorded on 2026-12-06 at commit `8bf4c6c`.

## Source plan

The approved build plan (kept outside the repository) ordered the work: the acceptance test
first, then money, parsing, ledger and checks, payouts, reports, the CLI with PostgreSQL, the
API, and an independent review. The user journeys below come from `BRIEF.md`.

## User journeys

- As the Finance Lead, I want every discrepancy with its money at stake and an action, so
  that I can fix things without calling an engineer.
- As the Finance Lead, I want clean data left out, so that my team does not chase false
  alarms.
- As the Engineer, I want one command that gives the same result every time, so that I can
  rerun it safely.
- As the Engineer, I want to query the latest results by type, currency and status, so that I
  can answer questions without reading the whole report.
- As a Reviewer at Relyn, I want a rule change to touch one place and show in the tests, so
  that a live requirement change is quick.

## Task report

Each RED commit was run before the code existed. "Fails at import" means the module under
test did not exist yet: the test referenced the missing behaviour, so the failure was the
intended RED signal. Counts are quoted from the commit messages.

| Step | Behaviour | RED commit and result | GREEN commit and result |
|------|-----------|-----------------------|-------------------------|
| 1 | The 17 known discrepancies in the real exports | `8cde665`: fails at import | `2827b06`: acceptance test green (17 findings, exposure, payouts 48 matched, 1 explained, 1 missing); 151 passed |
| 2 | Integer money and half-up contract fees | `04334b9`: fails at import | `cff94a5`: `tests/test_money.py` 30 passed |
| 3 | Dublin times, day-first dates, numbered repeat lines | `03adebb`: fails at import | `ddd0d31`: parse and money tests 45 passed |
| 4 | Ledger, deduplication, linking, order checks | `9f3fd83`: fails at import | `2bbf68b`: ledger and checks tests 38 passed |
| 5 | Daily payouts, bank matching, gap explanation | `8e99288`: fails at import | `237184e`: `tests/test_payouts.py` 18 passed |
| 6 | Reconcile run, `report.json`, `REPORT.md` | `4df9f73`: fails at import | `2827b06`: 151 passed; ruff and mypy clean |
| 7 | Evidence and wording a finance lead can read | `9d01b28`: 5 failed, 57 passed | `6dc9782`: 156 passed |
| 8 | `recon run` and idempotent PostgreSQL ingestion | `688183f`: fails at import | `c865909`: 167 passed against PostgreSQL 17 |
| 9 | `GET /discrepancies`, `GET /payouts` | `f40f463`: fails at import; the other 167 pass | `6c33621`: 188 passed |
| 10 | Fixes from the independent review | `345e50f`: 17 new tests fail, 189 pass | `faee42b`: 207 passed; reports unchanged |
| 11 | A database run that fails stores nothing | `7be2902`: the failed run left 420 orders, the bad event and 50 bank lines stored | `8bf4c6c`: 208 passed; reports unchanged |

In step 10, one more test (a cancelled order whose books claim a refund the processor never
made) was added after the RED commit. It was seen failing before the fix and was committed
with it.

## Test specification

Results are from one run of the whole suite on 2026-12-06: `uv run pytest -q --cov=recon` with
`DATABASE_URL` set to a local PostgreSQL 17, giving 208 passed.

| # | What is guaranteed | Test | Test type | Result |
|---|--------------------|------|-----------|--------|
| 1 | The real exports give exactly the 17 known discrepancies | `tests/test_acceptance.py`: `test_reports_exactly_the_known_discrepancies` | acceptance | PASS |
| 2 | Exposure per currency and category matches the known totals | `tests/test_acceptance.py`: `test_exposure_per_currency_and_category` | acceptance | PASS |
| 3 | Clean orders and payouts that look odd are not reported | `tests/test_acceptance.py`: `test_clean_order_is_not_reported`, `test_clean_payout_matches` | acceptance | PASS |
| 4 | Contract fees round half-up on minor units | `tests/test_money.py`: `test_contract_fee_rounds_half_up_to_the_minor_unit` | unit | PASS |
| 5 | Dublin order times convert to UTC on both sides of the clock change | `tests/test_parse.py`: `test_order_times_before_dst_are_utc_plus_zero`, `test_order_times_after_dst_are_utc_plus_one` | unit | PASS |
| 6 | A payout day is the UTC day, not the Dublin day | `tests/test_payouts.py`: `test_activity_day_is_the_utc_day_not_the_dublin_day` | unit | PASS |
| 7 | Repeated webhook deliveries count once; a refund that arrives before its charge is kept | `tests/test_ledger.py`: `test_duplicate_webhook_deliveries_count_once`, `test_refund_received_before_its_charge_is_kept` | unit | PASS |
| 8 | A short payout equal to one unrecorded refund is explained, and counted once | `tests/test_payouts.py`: `test_short_payout_equal_to_an_unrecorded_refund_explains_both` | unit | PASS |
| 9 | A duplicate charge already refunded at the processor is clean | `tests/test_checks.py`: `test_duplicate_charge_refunded_at_the_processor_is_clean` | unit | PASS |
| 10 | Feeding the events file twice changes nothing | `tests/test_cli.py`: `test_feeding_the_events_file_twice_changes_nothing` | integration | PASS |
| 11 | Ingesting the same files twice stores each fact once | `tests/test_db.py`: `test_ingesting_the_same_files_twice_stores_each_fact_once` | integration, PostgreSQL | PASS |
| 12 | The database path and the file path give the same report | `tests/test_db.py`: `test_the_report_from_the_database_matches_the_files` | integration, PostgreSQL | PASS |
| 13 | A run that fails stores nothing | `tests/test_db.py`: `test_a_run_that_fails_stores_nothing` | integration, PostgreSQL | PASS |
| 14 | Arrival order and the machine's time zone do not change a byte | `tests/test_render.py`: `test_arrival_order_of_events_does_not_matter`, `test_machine_time_zone_does_not_matter` | unit | PASS |
| 15 | The API returns exactly the entries of `report.json` | `tests/test_api.py`: `test_discrepancies_are_exactly_those_in_report_json` | integration | PASS |
| 16 | An unknown filter value gets 422 with the allowed values | `tests/test_api.py`: `test_an_unknown_filter_value_is_refused_with_the_allowed_values` | integration | PASS |
| 17 | The committed reports are exactly what the code produces | `tests/test_cli.py`: `test_committed_reports_are_what_the_code_produces` | integration | PASS |

## Coverage and known gaps

Same run: 96% of statements and branches over `src/recon/` (1,159 statements, 22 missed).
The lowest module is `render.py` at 92%: the missed branches are report layouts the data and
the fixtures do not produce.

- No automated test runs the Docker Compose path (`make run`). It was run by hand on
  2026-12-06: the reconcile job exited 0 and wrote reports identical to the committed ones,
  two more `make report` runs changed nothing, and `make test-all` passed all 208 tests inside
  Docker, the PostgreSQL ones included.
- Whether `REPORT.md` reads well is judged by people. The tests check its sections and
  grouping.

## Merge evidence

The RED and GREEN checkpoint commits are kept on `main`. Nothing is squashed.
