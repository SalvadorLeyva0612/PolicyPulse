# ADR-004: .NET KPI API

## Context

KPIs are calculated by dbt in the `kpi` schema (ADR-003) and refreshed weekly. They must be served to two kinds of consumers:

- the MCP server, so AI assistants can query KPIs (ADR-001);
- a dashboard for business users.

Queries must be fast, costs must stay near zero, and the API must never calculate KPI formulas itself.

## Decision

### Stack

- **ASP.NET Core (.NET 10) Minimal APIs** with built-in OpenAPI.
- **Dapper + Npgsql** for data access. Both are open source.
- Hosted on Azure Container Apps, which scales to zero.

Why Dapper and not EF Core:

- dbt owns the schema. EF Core migrations and change tracking add no value to a read-only API and would conflict with dbt.
- Explicit SQL can be tuned directly with `EXPLAIN` and indexes.
- Dapper has minimal overhead.
- Trade-off: SQL is not compile-checked. Integration tests run every query against a real PostgreSQL instance through Testcontainers.

### Endpoints

| Endpoint | Purpose |
|----------|---------|
| `GET /kpis` | List KPI definitions from `kpi.kpi_definitions` |
| `GET /kpis/{kpi}` | Return KPI values. Query parameters: `period` (week, month, quarter, year), `from`, `to`, `product`, `coverage`, `channel`, `policyType`, `state`, `ageBand`, `groupBy`, `pageSize`, `cursor` |
| `GET /dimensions/{name}` | Return the valid values for a filter |
| `GET /health` | Liveness and readiness |

Every response includes `dataAsOf`, the timestamp of the last successful dbt build.

### Security

- **Microsoft Entra ID (JWT)** for authentication:
  - dashboard users sign in with their account;
  - the MCP server runs locally and calls the API with the signed-in user's token (ADR-006).
- Only callers with the `kpi.reader` app role are authorized.
- The database user is a read-only role with `SELECT` on the `kpi` schema only.
- `groupBy` and filter names are validated against a fixed allow-list, and values are always passed as parameters. SQL is never built by concatenating user input.

### Performance and limits

| Measure | Detail |
|---------|--------|
| Precomputed data | The API reads only `kpi` tables that dbt has already aggregated. No joins against facts at request time |
| Indexes | Indexes on period and filter columns, declared in the dbt model configuration so they are rebuilt with each run |
| Output cache | ASP.NET Core in-memory output cache. The cache key includes `dataAsOf`, so a new weekly build invalidates it automatically. No Redis, so no extra cost |
| HTTP caching | `ETag` and `Cache-Control` headers, so browsers and the dashboard reuse unchanged responses |
| Compression | Brotli or gzip on responses |
| Date-range limit | Weekly at most 104 weeks; monthly at most 60 months; quarterly and yearly unlimited |
| Pagination | Keyset (cursor) pagination. Default page size is 500 and the maximum is 5,000 |
| Rate limiting | Built-in ASP.NET Core rate limiter, applied per user and client app. The MCP client app gets its own, stricter limit |
| Performance target | p95 under 300 ms once the API is warm |

## Consequences

- Both the dashboard and the MCP server get the same numbers, because both go through the same endpoints over the same `kpi` tables.
- Scale-to-zero causes a cold start of a few seconds on the first request after idle time. Setting a minimum of one replica removes it but adds a monthly cost. Scale-to-zero is kept for the MVP.
- Because the cache is in memory, each replica has its own cache, and a restart clears it. This is acceptable because the data changes only once a week.
- New filters or KPIs require changes to the dbt `kpi` model, the allow-list, and integration tests together.
