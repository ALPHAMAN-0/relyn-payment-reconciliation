# C4 Deployment: Docker Compose on one machine

How the containers run with `docker compose up` (or `make run`). The repository defines no
production hosting; this is the local and review setup.

```mermaid
flowchart TB
    subgraph build ["Build [Deployment node: Docker build, Dockerfile]"]
        runtimeImg["<b>runtime image</b><br/>[Artifact: python 3.13 slim, uv]<br/>recon package, no dev tools"]
        testImg["<b>test image</b><br/>[Artifact: python 3.13 slim, uv]<br/>recon, tests, data"]
    end
    subgraph host ["Developer machine [Deployment node: Docker Engine, project harbourline-recon]"]
        dbI[("<b>Database</b><br/>[Container: postgres 17 alpine]<br/>named volume pgdata, no host port")]
        jobI["<b>Reconcile Job</b><br/>[Container: runtime image]<br/>one-shot, reads ./data, writes ./"]
        apiI["<b>API Server</b><br/>[Container: runtime image]<br/>127.0.0.1:8000"]
        testI["<b>Test suite</b><br/>[Container: test image]<br/>profile test, make test-all"]
    end

    runtimeImg -->|"Runs as"| jobI
    runtimeImg -->|"Runs as"| apiI
    testImg -->|"Runs as"| testI
    jobI -->|"Starts once the database is healthy<br/>[SQL/TCP 5432]"| dbI
    apiI -->|"Starts once the job has succeeded<br/>[SQL/TCP 5432]"| dbI
    testI -->|"Throwaway schema per test<br/>[SQL/TCP 5432]"| dbI

    classDef c4container fill:#438dd5,stroke:#2e6295,color:#ffffff
    classDef c4artifact fill:#ffffff,stroke:#438dd5,color:#000000,stroke-dasharray:3 3
    class dbI,jobI,apiI,testI c4container
    class runtimeImg,testImg c4artifact
    style build fill:none,stroke:#444444
    style host fill:none,stroke:#444444
```

Legend addition: a white box with a dashed border is a build artifact (a Docker image).

## Elements

| Element | Type | Technology | Responsibility |
|---------|------|------------|----------------|
| runtime image | Artifact | `Dockerfile` target `runtime` | The installed `recon` package; runs as uid 1000 |
| test image | Artifact | `Dockerfile` target `test` | The runtime plus dev tools, `tests/`, `data/` and the committed reports |
| Database | Container | `postgres:17-alpine` | Trust authentication inside the project network only; no port published to the host |
| Reconcile Job | Container | runtime image | `recon run --data /data --out /out`; read-only root file system, all capabilities dropped |
| API Server | Container | runtime image | `uvicorn recon.api:app`; published on 127.0.0.1 only |
| Test suite | Container | test image | `pytest`, database tests included |

## Relationships

| From | To | Description | Protocol / technology |
|------|----|-------------|-----------------------|
| Reconcile Job | Database | Waits for the health check, then ingests and saves | SQL over TCP 5432 |
| API Server | Database | Starts after the Reconcile Job exits successfully; reads results | SQL over TCP 5432 |
| Test suite | Database | Creates and drops a schema per test | SQL over TCP 5432 |

The connection string is the `DATABASE_URL` environment variable, set in `docker-compose.yml`.

**Evidence:** `Dockerfile`, `docker-compose.yml`, `Makefile`, `.dockerignore`
