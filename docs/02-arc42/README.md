# arc42 architecture documentation

The Harbourline Reconciliation Service reads three exports: orders from the Booking
Application, webhook events from the Payment Processor and payout lines from the Bank. It
finds every place where they disagree and writes a plain-language report for the Finance
Lead, plus `report.json` for machines. It is one small Python 3.13 package. A pure,
deterministic core does the reconciling. Around it sit a command-line job, a PostgreSQL
store that makes ingestion idempotent, and a read-only FastAPI service over the latest
results. Docker Compose runs them together.

| § | Section | Summary |
|---|---------|---------|
| 1 | [Introduction and goals](01-introduction-and-goals.md) | What the service does for the Finance Lead, and five quality goals in priority order |
| 2 | [Architecture constraints](02-architecture-constraints.md) | Python 3.13 and PostgreSQL 17, a six-hour budget, a requirement change made live in the review |
| 3 | [Context and scope](03-context-and-scope.md) | Three exports in; two reports and a read-only API out; no live link to any outside system |
| 4 | [Solution strategy](04-solution-strategy.md) | A pure core with thin shells, integer money, UTC payout days, natural keys |
| 5 | [Building block view](05-building-block-view.md) | Five containers and the modules inside the Reconcile Job and the API Server |
| 6 | [Runtime view](06-runtime-view.md) | A run through the database, the two reconciliation steps, an API query, a run that stops on bad data |
| 7 | [Deployment view](07-deployment-view.md) | Docker Compose on one machine, the `make` commands, one environment variable |
| 8 | [Crosscutting concepts](08-crosscutting-concepts.md) | Money, time, idempotency, transactions, errors, security, testing |
| 9 | [Architecture decisions](09-architecture-decisions.md) | Index of the six ADRs |
| 10 | [Quality requirements](10-quality-requirements.md) | A quality tree and ten scenarios, each tied to a test or a configuration line |
| 11 | [Risks and technical debt](11-risks-and-technical-debt.md) | A database that only grows, silent linking rules, a report that does not scale |
| 12 | [Glossary](12-glossary.md) | Payment, payout and documentation terms |

**Quick tour (10 minutes):** §1 for what and why, §3 for the boundaries, §4 for the main
ideas, §5 for the parts.
