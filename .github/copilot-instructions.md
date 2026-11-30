# PolicyPulse repository instructions

## Repository state

This repository is at an early planning stage. [README.md](../README.md) is currently the only tracked file, and no application source, build configuration, test suite, or lint configuration is present yet. Do not assume framework-specific layouts or commands until the corresponding implementation files exist.

## Planned architecture

PolicyPulse is an insurance data platform with these planned components:

- **Ingestion:** idempotent loading of policy and claims source files.
- **Warehouse:** PostgreSQL with dbt, organized as a star schema.
- **API:** A .NET API exposing KPI results.
- **AI integration:** An MCP server that allows AI assistants to query KPIs safely.
- **Delivery:** GitHub Actions for CI/CD to Azure.

When implementation starts, preserve separation between file ingestion, warehouse transformation, KPI API logic, and MCP tooling. Changes that affect a KPI or data contract should be traced across its source transformation and API/MCP exposure rather than implemented in only one layer.

## Build, test, and lint

No build, test, or lint commands are defined in the repository today. Do not add or document commands as established until a package manifest, project file, dbt project, or CI workflow defines them.

Before choosing a command for a newly added component, inspect its own manifest and repository CI workflow. Once commands exist, prefer repository scripts and CI definitions over ad hoc invocations.

## Key conventions

- Keep ingestion idempotent: rerunning a file load must not create duplicate policy or claims records.
- Treat policy and claims ingestion as distinct source domains, but keep shared loading safeguards and data-quality behavior consistent.
- Use PostgreSQL and dbt as the analytical warehouse path; avoid bypassing dbt transformations for KPI calculations when those calculations belong in the warehouse.
- Keep dbt warehouse output as a star schema with fact and dimension boundaries explicit in model names and relationships.
- Expose KPIs through the .NET API and MCP server from the same governed data definitions; do not create divergent KPI formulas between surfaces.
- Keep MCP access read-oriented unless a future requirement explicitly adds a write operation. Present data for AI assistants as safely scoped queries, not unrestricted database access.
- Store Azure deployment and GitHub Actions integration consistently in CI configuration once implementation begins; do not duplicate environment secrets or credentials in source files.
