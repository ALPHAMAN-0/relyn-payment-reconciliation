# 2. Architecture constraints

What was fixed before the design started: by the brief, by the tools chosen, and by convention.

## Technical constraints

| Constraint | Background / evidence |
|------------|----------------------|
| Python 3.13 | The brief allows Node.js (TypeScript) or Python. `pyproject.toml` requires Python 3.13 or later; `Dockerfile` builds on Python 3.13.13 slim |
| PostgreSQL for anything persisted | Required by the brief. `docker-compose.yml` runs PostgreSQL 17 (alpine) |
| psycopg 3.3, no ORM | `pyproject.toml`, `uv.lock`; the SQL is short enough to read in one go (`src/recon/db.py`) |
| FastAPI 0.165 on uvicorn 0.55, with Pydantic 2.14 | `uv.lock`; used only for the optional REST API |
| uv 0.13 manages dependencies, locked in `uv.lock` | `Dockerfile`, `Makefile` |
| The input is three files in fixed formats | `BRIEF.md`, `data/` |
| One command end to end, producing `report.json` and `REPORT.md` | Required by the brief; `make run` runs `docker compose up --build` (`Makefile`) |
| A reviewer needs only Docker | `docker-compose.yml`, `Dockerfile`; `make local` and `make test` need uv instead |

## Organisational constraints

| Constraint | Background / evidence |
|------------|----------------------|
| Six hours of focused work; say what is unfinished | `BRIEF.md` |
| A fixed deadline; delivered as a private Git repository with its history intact | `BRIEF.md` |
| Deliverables besides the code: `REPORT.md`, `DECISIONS.md` (one page at most), `AI_USAGE.md` | `BRIEF.md` |
| AI tools are allowed but must be disclosed | `BRIEF.md` |
| A requirement is changed live during a 45-minute call, so the code must be easy to explain and to change | `BRIEF.md` |
| One maintainer | Git history |

## Conventions

| Constraint | Background / evidence |
|------------|----------------------|
| ruff with line length 100 and rule sets E, F, W, I, B, UP, SIM, DTZ and RUF; DTZ rejects naive datetimes | `pyproject.toml` |
| mypy in strict mode on `src/` | `pyproject.toml` |
| pytest with strict markers; `db` marks the tests that need PostgreSQL | `pyproject.toml` |
| `src/` layout, one module per concern, frozen dataclasses for records | `src/recon/` |
| Money in integer minor units everywhere | `src/recon/money.py`, [ADR-0002](../04-adr/0002-store-money-as-integer-minor-units.md) |
| One function per reconciliation rule, listed in `ORDER_CHECKS` | `src/recon/checks.py` |
| All report wording in one catalogue | `src/recon/findings.py` |
| Conventional Commits; test-first pairs are marked `(RED)` and `(GREEN)` | Git history |
| Documentation as code in `docs/`; decisions as MADR 4.0 records | `docs/`, [ADR-0001](../04-adr/0001-use-markdown-architectural-decision-records.md) |

**Evidence:** `BRIEF.md`, `pyproject.toml`, `uv.lock`, `Dockerfile`, `docker-compose.yml`, `Makefile`
