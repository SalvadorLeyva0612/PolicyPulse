# PolicyPulse Architecture

> Living document. Each section is closed step by step; detailed rationale lives in `docs/adr/`.

## 1. Context and end-to-end data flow

```
 Source systems                Secure landing            Ingestion job (Python)
 (policies, claims)  ──TLS──►  Azure Blob Storage  ───►  decrypt · parse · validate
 Excel / CSV / JSON / XML      (encrypted at rest)       · idempotent load
 optionally PGP-encrypted                                      │ TLS
                                                               ▼
                         ┌──────────────── PostgreSQL ────────────────┐
                         │ raw  →  staging  →  intermediate           │
                         │                 →  marts (star schema)     │
                         │                 →  kpi (governed contract) │
                         └────────────────────────▲───────────────────┘
                                                  │ read-only role, TLS
                                           .NET KPI API ◄── MCP server ◄── AI assistant
                                                  ▲
                                           other clients
```

### Component boundaries

| Component | Owns | Must not |
|-----------|------|----------|
| Ingestion (Python) | Receiving, decrypting, parsing and validating files; loading the `raw` schema idempotently | Apply business logic or KPI calculations |
| dbt (Python) | Everything from `staging` onward, including KPI formulas in the `kpi` schema | Read files directly |
| .NET KPI API | Exposing `kpi` results with authentication, validation and filtering | Calculate KPIs or read `raw`/`staging` |
| MCP server | Exposing API endpoints as safe, read-only tools for AI assistants | Connect to PostgreSQL |

### Decisions

| Decision | Choice |
|----------|--------|
| MCP data access | MCP calls the .NET API; it has no database credentials |
| Ingestion language | Python (same runtime as dbt) |
| Load frequency | Daily batch |
| Orchestration | Scheduled Azure Container Apps Jobs: ingestion daily; `dbt build` weekly (Mondays) |
| Business domain | Auto insurance (Autos) |
| Source formats | Excel (`.xlsx`), CSV, JSON, XML |
| Security | Sensitive data must reach the database; files may arrive encrypted and every hop must be protected (see step 2) |
| Cost | Near-zero; open source preferred unless it requires an always-on server |

## 2. Secure ingestion

Details: [ADR-002](adr/ADR-002-secure-ingestion.md).

```
Internal user ─Entra login─► Upload portal (FastAPI, HTTPS)
                               │ check source · real file type · size · PGP policy
                               ▼
                         Blob "landing" ──► Daily job (Python)
                               │              decrypt PGP in memory (key in Key Vault)
                               │              parse → canonical schema → validate
                               │              skip already-loaded SHA-256 (ingestion_manifest)
                               │              encrypt sensitive columns (AES-GCM + HMAC)
                               │              upsert into raw / secure
                               ▼
                         Blob "quarantine" (rejected files)
```

### Security layers

| Layer | Control |
|-------|---------|
| Transport | HTTPS portal with Entra ID login; TLS to PostgreSQL (`verify-full`) |
| File | Optional or required OpenPGP per source (GnuPG); private key in Key Vault; decrypted in memory only |
| Column | Tier 1 (personal data): `_enc` + `_hash`. Tier 2 (biometrics and signatures): `_enc` only, separate table, role and key |
| Exposure | dbt, marts and `kpi` use HMACs only; the API and MCP read `kpi` only |
| Data | Synthetic data only |

### Stack and estimated cost

| Piece | Choice | Approx. USD/month |
|-------|--------|-------------------|
| Portal and jobs | FastAPI and Python on Azure Container Apps (scale to zero) | 0 (free grant) |
| File storage | Azure Blob Storage | < 1 |
| Keys | Azure Key Vault Standard | < 0.10 |
| Encryption | GnuPG, Python `cryptography` | 0 |
| Images | GitHub Container Registry | 0 |
| Database | PostgreSQL Flexible Server B1ms | 0 for the first 12 months, then about 13 |

## 3. Warehouse model (auto insurance)

Details: [ADR-003](adr/ADR-003-auto-star-schema.md).

```
raw → staging → intermediate → marts (star) → kpi (contract read by the API)

                  dim_date   dim_product   dim_coverage   dim_vehicle
                       \          |             |            /
 dim_policyholder ── fct_policy_transactions / fct_premium_earned_daily ── dim_policy
 (HMAC, country,                  |
  state)          dim_channel ── fct_claims ── dim_claim_cause / dim_claim_status
                  (commercial         |
                   address)   fct_claim_transactions
```

- KPIs: written premium, earned premium, loss ratio, frequency, severity, retention, and average settlement time.
- Individual and fleet policies: facts are at vehicle level, and exposure is measured in vehicle-years.
- `kpi.kpi_weekly` stores additive components. Monthly, quarterly and yearly models sum them and recalculate the ratios.
- Visible: country and state of residence, age band, commercial addresses, and state of loss. Claim loss addresses, VIN, license plates, and all other policyholder personal data are encrypted.

## 4. KPI API (.NET)

Details: [ADR-004](adr/ADR-004-kpi-api.md).

```
Dashboard (users, Entra login) ─┐
                                ├─JWT─► ASP.NET Core Minimal API ──Dapper──► kpi schema (read-only role)
MCP server (user's token) ──────┘        auth · allow-list · rate limit · output cache (keyed by dataAsOf)
```

- Endpoints: `GET /kpis`, `GET /kpis/{kpi}`, `GET /dimensions/{name}`, `GET /health`.
- Fast by design: precomputed `kpi` tables, indexes from dbt, in-memory output cache, ETag, compression.
- Limits: date ranges capped per period, cursor pagination (max 5,000 rows), per-client rate limits.

## 5. Dashboard (thin consumer)

Details: [ADR-005](adr/ADR-005-dashboard.md).

- React + TypeScript (Vite), Apache ECharts, and MSAL login, hosted on Azure Static Web Apps Free.
- Two views: an overview and a KPI explorer.
- Reads only through the KPI API. No KPI logic and no personal data in the front end.

## 6. MCP server

Details: [ADR-006](adr/ADR-006-mcp-server.md).

```
AI client (Claude Desktop, VS Code) ──stdio──► MCP server (C#, local .NET tool)
                                                  │ MSAL: user signs in with Entra
                                                  ▼ HTTPS + user's JWT
                                               KPI API
```

- Tools: `list_kpis`, `get_kpi`, `list_dimension_values`. All read-only, with closed parameters.
- Responses are capped at 200 rows and always include `dataAsOf` and the KPI formula.
- No secrets, no database access, and no hosting cost.

## 7. Infrastructure and CI/CD

Details: [ADR-007](adr/ADR-007-infrastructure-cicd.md).

```
GitHub (public repo)
  PR   ─► CI: ruff/pytest · dbt build · .NET + Testcontainers · React build · bicep lint · CodeQL · gitleaks
  main ─► CD (OIDC, no secrets): images → GHCR · Bicep deploy · Container Apps update · SWA deploy

Azure (single environment)
  Container Apps env: portal · API · ingestion job (daily) · dbt job (weekly)
  PostgreSQL B1ms (public + firewall, Entra-only auth, TLS) · Blob · Key Vault · Static Web App
  Application Insights (daily cap) · budget alert at USD 10
```

- Local development: Docker Compose with PostgreSQL and Azurite.
- Database security does not rely on the network: Entra-only authentication, per-component roles, TLS, and column encryption.

## 8. Data quality and operations

Details: [ADR-008](adr/ADR-008-data-quality-operations.md).

```
transient failure ──► retry (tenacity · dbt retries · dbt retry · job retry limit)
                          └─ still failing ─┐
critical dbt test ──► kpi models skipped ───┼─► job exits non-zero ─► Azure Monitor alert ─► email + log link
bad file ──► quarantine ────────────────────┘
```

- Previous week's KPIs stay in place when a run fails; `dataAsOf` shows the last successful run.
- Structured JSON logs with `run_id`, including every failed dbt test.
- Synthetic data: Faker `es_MX`, about 20,000 individual and 200 fleet policies, 2 years of history, all four formats, plus deliberately invalid files.

## ADR index

| ADR | Topic |
|-----|-------|
| [001](adr/ADR-001-postgresql.md) | PostgreSQL as the warehouse |
| [002](adr/ADR-002-secure-ingestion.md) | Secure, idempotent file ingestion |
| [003](adr/ADR-003-auto-star-schema.md) | Auto insurance star schema and weekly KPIs |
| [004](adr/ADR-004-kpi-api.md) | .NET KPI API |
| [005](adr/ADR-005-dashboard.md) | Thin React dashboard |
| [006](adr/ADR-006-mcp-server.md) | Local MCP server in C# |
| [007](adr/ADR-007-infrastructure-cicd.md) | Azure infrastructure and CI/CD |
| [008](adr/ADR-008-data-quality-operations.md) | Data quality, retries, alerts, and synthetic data |
