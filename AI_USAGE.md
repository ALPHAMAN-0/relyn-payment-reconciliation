# AI usage

**My estimate: about 60% of this work was done with AI and 40% by me.** It is my own estimate
of the effort, not a measurement. The tables below show which tools I used and who did what.

## Tools

**Claude Code**, Anthropic's coding agent for the terminal, with the **Claude Opus 5.5** model.
It ran on my computer in this repository. It wrote most of the code, the tests and the
documents, and ran the commands, following a plan I approved first.

Inside Claude Code I used these ECC skills and agents:

| Skill or agent | Used for |
|----------------|----------|
| `ecc:plan`, and plan mode with its Plan agent | The build plan and the list of expected findings, approved by me before any code |
| `ecc:tdd-workflow` | Test first: each step is a commit with a failing test `(RED)`, then the code that makes it pass `(GREEN)` |
| `ecc:python-patterns`, `ecc:python-testing` | Package layout, typing, pytest fixtures and parametrised cases |
| `ecc:postgres-patterns` | The schema, natural keys and idempotent upserts |
| `ecc:docker-patterns` | The Dockerfile and the hardened Compose stack |
| `ecc:api-design` | The read-only API: filters, and the 422 and 503 answers |
| `ecc:python-reviewer` agent | An independent review of the rules; its findings were fixed test-first (`345e50f`, `faee42b`) |
| `documentation` skill | The `docs/` folder: arc42, C4 diagrams, decision records, traceability matrix |
| `ecc:verification-loop` | The final checks: package build, types, lint, tests with coverage, secret scan, diff review |

Tools that are not AI: pytest, ruff, mypy, and gitleaks, which scans for secrets before every
commit and push.

## Who did what

| Area | What the AI did | What I did |
|------|-----------------|------------|
| Scope | Read every row of the three exports and listed the traps: time zones, half-cent fees, repeated and out-of-order webhooks | Read the brief. Chose Python 3.13, PostgreSQL with Docker Compose, test-first development with ECC skills, and docs as code. Named the repository |
| Plan | Drafted the design, the build order and the expected findings | Reviewed the plan and approved it before any code was written |
| Code and tests | Wrote the code and the tests, with a failing test before each change, and ran them | Set the way of working above; my checks are listed below |
| Review | Ran an independent review agent and fixed what it found, test-first | My checks are listed below |
| Documents | Drafted README, DECISIONS, the `docs/` folder and this file | Chose how AI use is disclosed here; my checks are listed below |

## Checked by me before submitting

- [ ] Each of the 17 findings checked against the raw rows in `data/`.
- [ ] The judgement calls in DECISIONS.md made my own: the repeated bank line, ORD-100152 and
      the fees of 26 March.
- [ ] The report wording in `src/recon/findings.py` read, and adjusted for the finance lead.
- [ ] Live changes rehearsed: a payout lag in business days, payout days in Dublin time, and a
      fee change from a given date.
