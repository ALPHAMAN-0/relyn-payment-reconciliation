# 7. Deployment view

Where the service runs and how to start it.

## Infrastructure

Docker Compose runs everything on one machine, as the project `harbourline-recon`. The
repository defines no production hosting. Diagram:
[C4 deployment diagram](../03-c4-model/05-deployment.md).

| Compose service | Image | What it does |
|-----------------|-------|--------------|
| `db` | `postgres:17-alpine` | The Database, on the named volume `pgdata`, with a `pg_isready` health check and no port published to the host |
| `reconcile` | `Dockerfile` target `runtime` | Runs `recon run --data /data --out /out` once `db` is healthy; reads `./data` read-only and writes both reports into the project folder |
| `api` | `Dockerfile` target `runtime` | Runs uvicorn on port 8000, published on `127.0.0.1` only, once `reconcile` has exited successfully |
| `tests` | `Dockerfile` target `test` | Profile `test`: runs the whole test suite against `db` |

The `reconcile`, `api` and `tests` containers run as a non-root user, with a read-only root
file system, no Linux capabilities and `no-new-privileges`.

## Environments

| Environment | How it is reached |
|-------------|-------------------|
| Local, with Docker | `make run` (`docker compose up --build`): reports in the project folder, API at `http://127.0.0.1:8000`, interactive docs at `/docs` |
| Local, without Docker | `make local`: reconciles in memory with uv (`recon run --no-db`); no database and no API |
| Tests | `make test` (no database) or `make test-all` (in Docker, with PostgreSQL) |

No other environment, such as staging or production, is defined in the repository.

## Build and run

| Command | What it does |
|---------|--------------|
| `make run` | PostgreSQL, the reconcile job, then the API |
| `make report` | One reconcile run through PostgreSQL; rewrites `REPORT.md` and `report.json` |
| `make local` | The same report without Docker or a database |
| `make test` | The fast tests, no database |
| `make test-all` | Every test, the PostgreSQL ones included, in Docker |
| `make lint` | ruff and mypy |
| `make reset` | Stops everything and deletes the database volume |

## Configuration

| Environment variable | Purpose | Required |
|----------------------|---------|----------|
| `DATABASE_URL` | The PostgreSQL connection for `recon run` and the API; `docker-compose.yml` sets it for its services | For `recon run` unless `--no-db` is given, and for the API's results |
| `HOST_UID`, `HOST_GID` | The user and group that write the reports into the project folder from the `reconcile` container | No (default 1000) |

Business rules (fees, currencies, time zones, payout lag) are code, not environment: see
`Settings` in `src/recon/config.py`.

**Evidence:** `docker-compose.yml`, `Dockerfile`, `Makefile`, `.dockerignore`, `src/recon/cli.py`, `src/recon/api.py`
