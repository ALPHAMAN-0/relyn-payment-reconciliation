# 10. Quality requirements

The quality goals from [§1](01-introduction-and-goals.md#quality-goals) as concrete scenarios,
each checked by a test or by configuration.

## Quality tree

```mermaid
flowchart LR
    q["Quality"]
    fs["Functional suitability"]
    rel["Reliability"]
    us["Usability"]
    mt["Maintainability"]
    sec["Security"]
    q --> fs
    q --> rel
    q --> us
    q --> mt
    q --> sec
    fs --> qs1["QS-01 Every known discrepancy, nothing more"]
    fs --> qs2["QS-02 Exact money"]
    fs --> qs3["QS-03 The right payout day"]
    rel --> qs4["QS-04 The same files twice"]
    rel --> qs5["QS-05 Any arrival order or time zone"]
    rel --> qs6["QS-06 Bad input"]
    rel --> qs7["QS-07 Two runs at once"]
    us --> qs8["QS-08 The Finance Lead acts alone"]
    mt --> qs9["QS-09 A business rule changes"]
    sec --> qs10["QS-10 A request from another machine"]
```

## Quality scenarios

| ID | Quality | Scenario | Measure | Related requirement |
|----|---------|----------|---------|---------------------|
| QS-01 | Functional suitability | The Engineer runs the service on the real exports → it reconciles them → the report lists exactly the 17 known discrepancies and none of the look-alikes | `tests/test_acceptance.py` compares the full set of finding ids and checks clean orders and payouts | FR-12, NFR-01 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-02 | Functional suitability | A fee works out at exactly half a cent → the service rounds it half-up on integer minor units → no float appears anywhere in `report.json` | `test_contract_fee_rounds_half_up_to_the_minor_unit`, `test_json_never_contains_floats` | NFR-01 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-03 | Functional suitability | A charge lands late on a Dublin summer evening → it counts on its UTC day → its payout is expected two calendar days later, even on a weekend | `test_activity_day_is_the_utc_day_not_the_dublin_day`, `test_payout_reaches_the_bank_two_calendar_days_later_even_on_a_weekend` | NFR-03 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-04 | Reliability | The Engineer feeds the same events file twice, or runs everything twice → the service stores each fact once → `report.json` and `REPORT.md` are byte-identical | `test_feeding_the_events_file_twice_changes_nothing`, `test_ingesting_the_same_files_twice_stores_each_fact_once`, `test_recon_run_through_the_database_twice_gives_identical_files` | FR-10, NFR-02 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-05 | Reliability | Events arrive in another order, or the machine runs in another time zone → the service reconciles → the report is byte-identical | `test_arrival_order_of_events_does_not_matter`, `test_machine_time_zone_does_not_matter` | NFR-02 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-06 | Reliability | An export holds a malformed line or event → the run stops → one line names the file and line or the event, exit code 1, no report written and nothing stored | `test_a_malformed_event_stops_the_run_and_names_it`, `test_a_broken_export_stops_the_run_and_names_the_problem`, `test_a_run_that_fails_stores_nothing` | NFR-06 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-07 | Reliability | A second `recon run` starts while one is running → it waits for the run lock → the two runs never mix their results | `test_only_one_run_at_a_time`, `test_recon_run_waits_for_a_run_in_progress` | NFR-08 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-08 | Usability | The Finance Lead opens `REPORT.md` → finds the money at stake per currency, what to do first, and one action per kind of problem with the IDs to look up → acts without calling an engineer | `test_markdown_has_the_sections_a_finance_lead_needs`, `test_markdown_groups_findings_of_one_type_under_one_action`; how well it reads: Target not defined | NFR-09 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-09 | Maintainability | A business rule changes, such as the payout lag or a fee rate → one value in `Settings` changes → the tests show the new behaviour | `test_payout_lag_comes_from_settings`, `test_contract_fee_follows_the_settings` | NFR-04 ([RTM](../05-rtm/README.md#non-functional-requirements)) |
| QS-10 | Security | Someone on another machine tries the API or the database → the API answers on `127.0.0.1` only and the database publishes no port → errors never show database details | `docker-compose.yml` (ports), `test_an_unreachable_database_gives_503_without_internals` | NFR-05 ([RTM](../05-rtm/README.md#non-functional-requirements)) |

**Evidence:** `tests/`, `docker-compose.yml`
