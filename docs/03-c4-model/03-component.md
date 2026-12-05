# C4 Level 3: Component, Reconcile Job and API Server

The modules inside the two running containers. Each component is one module in `src/recon/`.

## Reconcile Job

```mermaid
flowchart TB
    exp[("<b>Export Files</b><br/>[Container: CSV and JSON Lines]")]
    db[("<b>Database</b><br/>[Container: PostgreSQL 17]")]
    rep[("<b>Report Files</b><br/>[Container: Markdown and JSON]")]
    subgraph jobBoundary ["Reconcile Job [Container]"]
        cli["<b>CLI</b><br/>[Component: argparse]<br/>recon run: options, logging, errors"]
        parser["<b>Parser</b><br/>[Component: Python]<br/>Exports to typed records, UTC times, minor units"]
        settings["<b>Settings</b><br/>[Component: dataclass]<br/>Fee table, currencies, time zones, payout lag"]
        store["<b>Store</b><br/>[Component: psycopg 3]<br/>Idempotent ingestion, results, run lock"]
        recon["<b>Reconciler</b><br/>[Component: Python]<br/>Runs both steps, exposure, checked-and-fine"]
        ledger["<b>Ledger</b><br/>[Component: Python]<br/>Deduplicates events, links them to orders"]
        checks["<b>Order Checks</b><br/>[Component: Python]<br/>One rule per function, order against processor"]
        payouts["<b>Payout Matcher</b><br/>[Component: Python]<br/>Expected daily payouts against the bank"]
        catalogue["<b>Finding Catalogue</b><br/>[Component: Python]<br/>Types, priorities, categories, wording"]
        render["<b>Renderer</b><br/>[Component: Python]<br/>report.json and REPORT.md"]
    end

    cli -->|"Reads exports with"| parser
    parser -->|"Reads<br/>[file system]"| exp
    cli -->|"Stores and loads facts with"| store
    store -->|"Reads and writes<br/>[SQL]"| db
    cli -->|"Reconciles with"| recon
    recon -->|"Builds the ledger with"| ledger
    recon -->|"Checks orders with"| checks
    recon -->|"Matches payouts with"| payouts
    checks -->|"Creates findings from"| catalogue
    payouts -->|"Creates findings from"| catalogue
    checks -->|"Reads fees from"| settings
    payouts -->|"Reads payout rules from"| settings
    cli -->|"Renders with"| render
    render -->|"Writes<br/>[file system]"| rep

    classDef c4container fill:#438dd5,stroke:#2e6295,color:#ffffff
    classDef c4component fill:#85bbf0,stroke:#5d82a8,color:#000000
    class exp,db,rep c4container
    class cli,parser,settings,store,recon,ledger,checks,payouts,catalogue,render c4component
    style jobBoundary fill:none,stroke:#444444,stroke-dasharray:5 5
```

### Elements

| Element | Type | Source path | Responsibility |
|---------|------|-------------|----------------|
| CLI | Component | `src/recon/cli.py` | `recon run`: reads the files; with `DATABASE_URL` set, stores the facts, reconciles them and saves the results in one transaction under the run lock; writes both reports; stops with one clear line on bad input |
| Parser | Component | `src/recon/parse.py`, `src/recon/money.py` | Dublin wall-clock times to UTC, day-first bank dates, `"3,118.65"` and JPY to integer minor units, repeated bank lines numbered |
| Settings | Component | `src/recon/config.py` | Contract fees, currency exponents, payout time zone (UTC), books time zone (Europe/Dublin), payout lag (2 days) |
| Store | Component | `src/recon/db.py`, `src/recon/schema.sql` | Upserts keyed on natural identities, `load_facts`, `save_results`, `load_results`, one run at a time |
| Reconciler | Component | `src/recon/reconcile.py`, `src/recon/checked.py` | Deduplicates input, runs both reconciliation steps, sorts findings, exposure per currency, the checked-and-fine counts |
| Ledger | Component | `src/recon/ledger.py` | One record per charge, refund and dispute; links each to an order by payment intent, then by cleaned order id |
| Order Checks | Component | `src/recon/checks.py` | Status against money, duplicates, amounts, currencies, refunds, disputes, fees, unmatched activity |
| Payout Matcher | Component | `src/recon/payouts.py` | Expected payout per currency and UTC day, bank matching, explaining a gap by a lost refund |
| Finding Catalogue | Component | `src/recon/findings.py` | Each finding type's title, priority, money category and recommended action |
| Renderer | Component | `src/recon/render.py` | Canonical JSON (no floats, sorted keys) and the Markdown report |

### Relationships

| From | To | Description | Protocol / technology |
|------|----|-------------|-----------------------|
| CLI | Parser | Reads the exports | Python call |
| CLI | Store | Stores facts, loads them back, saves results | Python call |
| Store | Database | Reads and writes | SQL over TCP |
| CLI | Reconciler | Runs `reconcile()` | Python call |
| Reconciler | Ledger, Order Checks, Payout Matcher | Builds the ledger, checks orders, matches payouts | Python call |
| Order Checks, Payout Matcher | Finding Catalogue | Create findings with `new_finding()` | Python call |
| Order Checks, Payout Matcher | Settings | Read the fee table and payout rules | Python call |
| CLI | Renderer | Renders both reports | Python call |

## API Server

```mermaid
flowchart TB
    eng(["<b>Engineer</b><br/>[Person]"])
    db[("<b>Database</b><br/>[Container: PostgreSQL 17]")]
    subgraph apiBoundary ["API Server [Container]"]
        routes["<b>API Routes</b><br/>[Component: FastAPI]<br/>Filters, validation, 503 when no data"]
        reader["<b>Store</b><br/>[Component: psycopg 3]<br/>load_results"]
    end

    eng -->|"GET /discrepancies, GET /payouts<br/>[JSON/HTTP]"| routes
    routes -->|"Reads the latest run with"| reader
    reader -->|"Reads<br/>[SQL]"| db

    classDef c4person fill:#08427b,stroke:#052e56,color:#ffffff
    classDef c4container fill:#438dd5,stroke:#2e6295,color:#ffffff
    classDef c4component fill:#85bbf0,stroke:#5d82a8,color:#000000
    class eng c4person
    class db c4container
    class routes,reader c4component
    style apiBoundary fill:none,stroke:#444444,stroke-dasharray:5 5
```

### Elements

| Element | Type | Source path | Responsibility |
|---------|------|-------------|----------------|
| API Routes | Component | `src/recon/api.py` | `GET /health`, `GET /discrepancies?type=&currency=&severity=`, `GET /payouts?status=&currency=`; refuses unknown filter values with 422 |
| Store | Component | `src/recon/db.py` | The same module as in the Reconcile Job; the API only calls `load_results` |

### Relationships

| From | To | Description | Protocol / technology |
|------|----|-------------|-----------------------|
| Engineer | API Routes | Queries the latest run | JSON over HTTP |
| API Routes | Store | Loads the saved discrepancies and payouts | Python call |
| Store | Database | Reads the results tables | SQL over TCP |

No component diagram for the Database, the Export Files or the Report Files: they hold data
and have no internal structure of their own.

**Evidence:** `src/recon/`
