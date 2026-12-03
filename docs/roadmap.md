# PolicyPulse Roadmap

Twelve build weeks from December 2026 to March 2027, plus a holiday buffer. Each week ends with something that runs and is covered by CI. Every component adds its own CI job in the same week it is created.

| Week | Dates | Focus | Deliverables |
|------|-------|-------|--------------|
| 1 | Dec 7–13 | Foundation and data contracts | Repo conventions, Docker Compose (PostgreSQL + Azurite), schemas and roles, canonical schemas for policies and claims, first CI workflow |
| 2 | Dec 14–20 | Synthetic data generator | Individual and fleet policies, claims, and claim transactions; Excel, CSV, JSON, and XML output; optional PGP; deliberately invalid files |
| – | Dec 21–Jan 3 | Buffer (holidays) | Catch-up only |
| 3 | Jan 4–10 | Ingestion core | Parsers for the four formats, pandera validation, `ingestion_manifest`, idempotent upsert into `raw` |
| 4 | Jan 11–17 | Ingestion security | PGP decryption in memory, column encryption (AES-GCM + HMAC), derived attributes, `secure` table, quarantine, retries |
| 5 | Jan 18–24 | dbt staging and intermediate | dbt project, staging models, premium proration, exposure, renewal linkage |
| 6 | Jan 25–31 | dbt marts | Dimensions (with SCD2 snapshots) and facts, generic and business-rule tests |
| 7 | Feb 1–7 | dbt KPI contract | `kpi_weekly` and rollups, `kpi_definitions`, `refresh_log`, publication blocked on critical test failure |
| 8 | Feb 8–14 | KPI API | Endpoints, Dapper queries, allow-list, cache, limits, Testcontainers tests |
| 9 | Feb 15–21 | MCP server | Three tools, MSAL login, 200-row cap, .NET tool packaging |
| 10 | Feb 22–28 | Azure and upload portal | Bicep templates, OIDC CD pipeline, Container Apps jobs, Key Vault, FastAPI upload portal |
| 11 | Mar 1–7 | Dashboard | React overview and KPI explorer, MSAL login, Static Web Apps deploy |
| 12 | Mar 8–14 | Operations and polish | OpenTelemetry, alerts, budget alert, end-to-end demo, README and docs |

## Dependencies

```
contracts ─► generator ─► ingestion ─► dbt ─► API ─┬─► MCP
                                                    └─► dashboard
infra and portal (week 10) deploy what already runs locally
```

Everything runs locally with Docker Compose before it is deployed to Azure in week 10.
