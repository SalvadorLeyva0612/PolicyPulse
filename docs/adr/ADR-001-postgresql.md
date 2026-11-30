# ADR-001: Use PostgreSQL as the PolicyPulse Warehouse

## Context

PolicyPulse must ingest policy and claims data into an analytical star schema, support dbt transformations, and provide a PostgreSQL-based data source for the .NET KPI API and MCP server. Although SQL Server is familiar to the project team, PostgreSQL better demonstrates portable, open-source data platform skills and avoids tying the portfolio project to SQL Server licensing and tooling.

## Decision

PolicyPulse will use PostgreSQL as its analytical warehouse instead of SQL Server. dbt models, ingestion tables, and KPI queries will target PostgreSQL-compatible SQL and Azure-hosted PostgreSQL where applicable.

## Consequences

- PostgreSQL keeps the implementation portable across local and cloud environments and is suitable for an open-source portfolio project.
- Team knowledge must account for PostgreSQL-specific SQL syntax, tooling, extensions, and operational practices rather than relying on T-SQL experience.
- dbt, the .NET API, and MCP queries share one PostgreSQL data platform with a consistent star-schema data contract.
- SQL Server-specific features and deployment assumptions will not be part of the warehouse design.
