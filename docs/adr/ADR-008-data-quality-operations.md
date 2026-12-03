# ADR-008: Data Quality, Retries, Alerts, and Synthetic Data

## Context

Bad data must never reach the `kpi` contract that the API, dashboard, and MCP read (ADR-003 through ADR-006). Pipeline failures must be retried when they are transient and must notify someone with enough log detail to diagnose them. All environments use synthetic data only (ADR-002).

## Decision

### Failure types

| Type | Examples | Handling |
|------|----------|----------|
| Transient | Database connection drop, Key Vault or Blob timeout, throttling | **Automatic retry** with exponential backoff |
| Data quality | Critical dbt test fails; file fails schema validation | **No retry**, because the same input fails again. Block publication, log details, notify |
| Bad file | Wrong type, missing required PGP encryption, unparseable content | Move to `quarantine`, record in `raw.ingestion_manifest`, notify |

### Retries

| Level | Mechanism |
|-------|-----------|
| Python code (ingestion, portal) | `tenacity`: up to 3 attempts with exponential backoff (2 s to 30 s) on transient errors only |
| dbt connection | `retries: 3` in the dbt-postgres profile |
| dbt run | If the run fails for a transient reason, the job runs `dbt retry` once, which resumes from the failed node |
| Container Apps jobs | `replicaRetryLimit: 2` as the last safety net |

Ingestion is idempotent (ADR-002), so any retry is safe.

### Data quality

- **Ingestion** validates each file against the canonical schema with pandera before loading.
- **dbt tests**:
  - Generic tests: `unique`, `not_null`, `relationships`, `accepted_values`.
  - Business rules: premium ≥ 0 for new business, report date ≥ loss date, loss date within the policy term, and every vehicle belongs to a policy.
- Tests have one of two severities:
  - `error` (critical) blocks publication;
  - `warn` is logged but does not block.

### Blocking publication

- The weekly job runs `dbt build`. When an `error` test fails, dbt skips every downstream model, including the `kpi` models.
- The `kpi` tables are only rebuilt on success, so the previous week's KPIs stay in place and the API keeps serving them.
- `kpi.refresh_log` records each run (`run_id`, start and end time, status, failed tests). The API's `dataAsOf` comes only from the last **successful** run (ADR-004).

### Logs and notification

- Every component writes **structured JSON logs** to Application Insights, with `run_id`, component, source file, and step.
- After every dbt run, the job parses `run_results.json` and logs each failed test with its model, test name, and number of failing rows.
- The ingestion job and the dbt job **exit with a non-zero code** on any unrecovered failure, whether it is a data-quality failure or exhausted retries.
- An Azure Monitor **metric alert** on failed job executions sends an **email** through an action group. The email includes a link to a saved log query filtered by `run_id`.
- A second alert fires when a file lands in `quarantine`.

### Synthetic data generator

- `tools/data-generator/` uses Python and **Faker** (`es_MX` locale).
- Volume: about **20,000 individual policies** and **200 fleet policies**, with **2 years** of history including policy transactions, claims, and claim transactions.
- It generates CURP, RFC, and VIN values with valid formats, plus phones, emails, addresses, banking data, and placeholder signatures and fingerprints.
- It writes files in Excel, CSV, JSON, and XML, with optional PGP encryption.
- It also writes **deliberately invalid files** to test quarantine, validation, and alerts.

### Repository structure

```
contracts/              Canonical source-data schemas (pandera), shared by generator and ingestion
ingestion/              Python ingestion job
portal/                 FastAPI upload portal
dbt/                    dbt project
api/                    .NET solution: KPI API, MCP server, shared contracts, tests
dashboard/              React dashboard
infra/                  Bicep templates
tools/data-generator/   Synthetic data generator
docs/                   Architecture and ADRs
```

## Consequences

- Retries are only automatic for transient failures. Data failures need a person to fix the source data or the rule, and then re-run the job manually.
- The dashboard and MCP can show week-old KPIs after a failure. `dataAsOf` makes the age of the data visible to users.
- The marts may contain the rejected week's data until the next successful run. This is acceptable because only `kpi` is exposed.
- Metric alerts and email notifications cost a few cents per month.
