# C4 Level 2: Container, Harbourline Reconciliation Service

The parts that run or store data separately. The Reconcile Job does the work once per run;
the API Server only reads what the last run saved.

```mermaid
flowchart TB
    fin(["<b>Finance Lead</b><br/>[Person]"])
    eng(["<b>Engineer</b><br/>[Person]"])
    subgraph boundary ["Harbourline Reconciliation Service [Software System]"]
        exp[("<b>Export Files</b><br/>[Container: CSV and JSON Lines files]<br/>orders, webhook events, bank statement")]
        job["<b>Reconcile Job</b><br/>[Container: Python 3.13 CLI, recon run]<br/>Ingests, reconciles, writes the reports"]
        db[("<b>Database</b><br/>[Container: PostgreSQL 17]<br/>Facts as received and the latest results")]
        rep[("<b>Report Files</b><br/>[Container: Markdown and JSON files]<br/>REPORT.md and report.json")]
        api["<b>API Server</b><br/>[Container: FastAPI on uvicorn]<br/>Serves the latest discrepancies and payouts"]
    end

    eng -->|"Runs<br/>[make run, recon run]"| job
    job -->|"Reads<br/>[file system]"| exp
    job -->|"Stores facts, reads them back, saves results<br/>[SQL via psycopg 3]"| db
    job -->|"Writes<br/>[file system]"| rep
    api -->|"Reads the latest results<br/>[SQL via psycopg 3]"| db
    eng -->|"GET /discrepancies, GET /payouts<br/>[JSON/HTTP]"| api
    fin -->|"Reads REPORT.md"| rep

    classDef c4person fill:#08427b,stroke:#052e56,color:#ffffff
    classDef c4container fill:#438dd5,stroke:#2e6295,color:#ffffff
    class fin,eng c4person
    class exp,job,db,rep,api c4container
    style boundary fill:none,stroke:#444444,stroke-dasharray:5 5
```

## Elements

| Element | Type | Technology | Responsibility |
|---------|------|------------|----------------|
| Export Files | Container (data store) | CSV, JSON Lines | The three exports as received, in `data/` |
| Reconcile Job | Container | Python 3.13, `recon run` | Parses the exports, stores them idempotently, reconciles, writes the reports and saves the results |
| Database | Container (data store) | PostgreSQL 17 | Tables `orders`, `processor_events`, `bank_lines` (facts) and `discrepancies`, `payouts` (latest results) |
| Report Files | Container (data store) | Markdown, JSON | `REPORT.md` for the Finance Lead, `report.json` for machines |
| API Server | Container | FastAPI, uvicorn | Read-only `GET /health`, `GET /discrepancies`, `GET /payouts` |

## Relationships

| From | To | Description | Protocol / technology |
|------|----|-------------|-----------------------|
| Engineer | Reconcile Job | Starts a run | `make run`, `make report` or `recon run` |
| Reconcile Job | Export Files | Reads the three exports | File system |
| Reconcile Job | Database | Stores facts, reads them back for the report and replaces the results, in one transaction | SQL over TCP, psycopg 3 |
| Reconcile Job | Report Files | Writes `REPORT.md` and `report.json` | File system |
| API Server | Database | Reads the latest results | SQL over TCP, psycopg 3 |
| Engineer | API Server | Queries discrepancies and payouts | JSON over HTTP, 127.0.0.1:8000 |
| Finance Lead | Report Files | Reads the report | Markdown |

With `recon run --no-db` the Reconcile Job skips the Database and produces the same files.

**Evidence:** `src/recon/cli.py`, `src/recon/db.py`, `src/recon/schema.sql`, `src/recon/api.py`, `docker-compose.yml`
