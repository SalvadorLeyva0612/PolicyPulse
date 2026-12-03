# PolicyPulse repository instructions

## Repository state

The architecture is designed and development follows [docs/roadmap.md](../docs/roadmap.md). Design lives in [docs/architecture.md](../docs/architecture.md) and the ADRs in [docs/adr/](../docs/adr/). The local stack is [docker-compose.yml](../docker-compose.yml) (PostgreSQL 17 + Azurite); schemas and per-component roles are created by [infra/local/postgres/](../infra/local/postgres/). The ADRs are the source of truth for design decisions. Read the relevant ADR before implementing a component, and update it, or add a new ADR, when a decision changes.

## Architecture

PolicyPulse is an auto insurance data platform, covering individual and fleet policies. Data flows in this order:

1. **Upload portal** (`portal/`, FastAPI): internal users sign in with Entra ID and upload Excel, CSV, JSON, or XML files, optionally PGP-encrypted. ADR-002.
2. **Ingestion** (`ingestion/`, Python, daily job): decrypts files in memory, parses them into a canonical schema, validates them, encrypts sensitive columns, and loads `raw` and `secure` idempotently. ADR-002, ADR-008.
3. **Warehouse** (`dbt/`, weekly job): PostgreSQL with dbt, organized as `staging` → `intermediate` → `marts` (star schema) → `kpi`. ADR-001, ADR-003.
4. **KPI API** (`api/`, ASP.NET Core Minimal APIs + Dapper): read-only access to the `kpi` schema. ADR-004.
5. **Dashboard** (`dashboard/`, React + ECharts): a thin consumer of the API. ADR-005.
6. **MCP server** (`api/`, C#, local over stdio): read-only tools that call the API with the user's token. ADR-006.
7. **Infrastructure** (`infra/`, Bicep) and GitHub Actions with OIDC to a single Azure environment. ADR-007.

Synthetic test data comes from `tools/data-generator/` (ADR-008).

## Build, test, and lint

No build, test, or lint commands exist yet. Do not document commands as established until a package manifest, project file, dbt project, or CI workflow defines them. Once they exist, prefer repository scripts and CI definitions over ad hoc invocations.

## Key conventions

### Data and KPIs

- Ingestion must be idempotent: skip a file whose decrypted SHA-256 is already in `raw.ingestion_manifest`, and upsert on business key plus effective date.
- KPI formulas live only in the dbt `kpi` schema.
  - The API, dashboard, and MCP never calculate KPIs. They only filter and select.
  - `kpi` tables store additive numerators and denominators. Rollups sum the components and then recalculate ratios; they never average ratios.
- Fact tables are at vehicle level, so individual and fleet policies share one model. Exposure is measured in vehicle-years.
- Changes to a KPI or data contract must be traced across the dbt model, the API allow-list, the MCP tool parameters, and the tests.

### Sensitive data

- Policyholder personal data is encrypted at column level in Python with AES-256-GCM, using keys held in Azure Key Vault. Never use `pgcrypto`, and never let keys reach the database.
- Tier 1 fields are stored as `<field>_enc` plus `<field>_hash` (HMAC):
  - phone, CURP, RFC, email, address, birth date, NSS, banking data, VIN, and license plate.
- Tier 2 fields are stored as `_enc` only in `secure.biometric_artifacts`, with a separate key and database role:
  - digital signatures and fingerprints.
- Claim loss addresses are stored as `_enc` only.
- Data that may be visible: policyholder country and state of residence, age band at the start of each policy term, commercial addresses, and state of loss. Ingestion derives these before encrypting the source fields.
- dbt models never select `_enc` columns. `marts` and `kpi` must not contain personal data.
- Use synthetic data only. Never commit real personal data, secrets, or private keys. The repository is public.

### Security

- Parse XML with `defusedxml`. Accept only `.xlsx` for Excel.
- The API builds SQL from a fixed allow-list of filters and `groupBy` columns, and passes all values as parameters. Never concatenate user input into SQL.
- MCP tools are read-only and have closed parameters. Responses are capped at 200 rows and include `dataAsOf` and the KPI formula.
- Azure services authenticate with Managed Identity and Entra ID. PostgreSQL uses Entra-only authentication and TLS, with separate roles per component.

### Operations

- Retry only transient failures:
  - Python code uses `tenacity`;
  - dbt uses the profile's `retries` setting and `dbt retry`;
  - Container Apps jobs use their retry limit.
- Never retry data-quality failures. A failing `error`-severity dbt test must block the `kpi` refresh, log details with the `run_id`, and make the job exit with a non-zero code so the alert fires.
- Write structured JSON logs through OpenTelemetry to Application Insights.

### Cost and scope

- Keep costs near zero and prefer open source, unless the only open-source option requires an always-on server.
- PolicyPulse is a data platform project. Keep the dashboard thin, and push new metrics into dbt and the API rather than into the UI.
