# ADR-007: Azure Infrastructure and CI/CD

## Context

PolicyPulse runs on Azure and is delivered with GitHub Actions. The repository is **public** (portfolio project) and uses synthetic data only (ADR-002). Costs must stay near zero, with open source preferred.

## Decision

### Repository and environments

- The GitHub repository is **public**. Secrets never live in the repository. The PGP **public** key may be committed; the private key exists only in Key Vault.
- There is **one Azure environment**. Local development uses **Docker Compose** with PostgreSQL and Azurite (the Blob Storage emulator).

### Infrastructure as code

- All Azure resources are defined in **Bicep** (`infra/`), which is open source (MIT) and needs no state file.
- Resources:
  - Container Apps environment (Consumption plan), with:
    - the upload portal app;
    - the API app;
    - the ingestion job (daily);
    - the dbt job (weekly, Mondays).
  - Azure Database for PostgreSQL Flexible Server (B1ms).
  - Storage account with the `landing` and `quarantine` containers.
  - Key Vault.
  - Static Web App (Free) for the dashboard.
  - Log Analytics workspace and Application Insights.
  - Entra ID app registrations: API, dashboard, MCP public client, and upload portal.
- Container images are published to **GitHub Container Registry**.

### Network and database access

PostgreSQL uses **public access protected by a firewall**. No VNet is used. Because Consumption Container Apps have no fixed outbound IP, protection is layered:

| Layer | Control |
|-------|---------|
| Firewall | Allow Azure services, plus the administrator's IP when needed. Remove the administrator rule when it is not in use |
| Authentication | **Entra ID only**. Password authentication is disabled. The ingestion job, the dbt job, and the API connect with their Managed Identities |
| Authorization | Separate database roles: ingestion writes `raw` and `secure`; dbt reads `raw` and writes `staging` through `kpi`; the API reads only `kpi` |
| Transport | TLS required (`require_secure_transport = on`, clients use `sslmode=verify-full`) |
| Data | Sensitive columns are encrypted with keys that are not in the database (ADR-002) |

### GitHub to Azure

- GitHub Actions authenticates to Azure with **OIDC federated credentials**. No Azure secrets are stored in GitHub.
- Deployments run from a protected `production` GitHub environment that only accepts the `main` branch.

### CI (every pull request)

| Component | Checks |
|-----------|--------|
| Ingestion (Python) | `ruff`, `pytest` |
| dbt | `dbt build` (models and tests) against a temporary PostgreSQL service container loaded with synthetic data |
| API and MCP (.NET) | Build and tests, including Dapper integration tests with Testcontainers |
| Dashboard (React) | Lint, type check, build |
| Infrastructure | `bicep build` and lint |
| Security | CodeQL, Dependabot, gitleaks (secret scanning) |

### CD (merge to `main`)

1. Build the images and push them to GHCR, tagged with the commit SHA.
2. Deploy the Bicep templates.
3. Update the Container Apps and jobs to the new images.
4. Deploy the dashboard to Static Web Apps.

The MCP server is published as a .NET tool on GitHub releases (ADR-006).

### Observability and cost control

- The .NET and Python components send logs, traces, and metrics to Application Insights through OpenTelemetry.
- Log Analytics has a **daily ingestion cap** to stay within the free tier.
- An Azure **budget alert** fires at USD 10 per month.

## Consequences

- The database has a public endpoint. "Allow Azure services" lets other Azure tenants reach the port, so security depends on Entra-only authentication, TLS, and column encryption rather than on the network. This is accepted because the data is synthetic and the cost of a VNet setup is avoided.
- A single environment means changes are tested in CI and locally before reaching Azure. Failed deployments affect the only environment, so rollback means redeploying the previous image tag.
- A public repository gives free CodeQL, GHCR, and Actions minutes. It also means every commit is public, so secret scanning is mandatory.
- If real data is ever used, move to a VNet with private PostgreSQL access and a staging environment.
