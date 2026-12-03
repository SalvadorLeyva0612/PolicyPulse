# ADR-005: Thin React Dashboard

## Context

Business users need to see KPIs visually. PolicyPulse is a **data platform** project: the focus is ingestion, the dbt warehouse, the governed KPI contract, the API, and MCP. The dashboard must therefore stay small and must not become a second source of KPI logic.

Costs must stay near zero, with open source preferred (ADR-002).

## Decision

- Build a custom **React + TypeScript** single-page app with **Vite**.
- Draw charts with **Apache ECharts**.
- Sign users in with **MSAL React** (Microsoft Entra ID), using the same `kpi.reader` role as the API (ADR-004).
- Host it on **Azure Static Web Apps (Free plan)**.
- The dashboard reads data **only through the KPI API**. It never connects to PostgreSQL.
- It does **not calculate KPIs**. It only displays values, ratios, and `dataAsOf` exactly as the API returns them.

### Scope (MVP)

| View | Content |
|------|---------|
| Overview | One card per KPI showing the latest closed week versus the previous week, plus a trend line, and the `dataAsOf` date |
| KPI explorer | Pick a KPI, period (week, month, quarter, year), date range, filters, and one `groupBy` dimension; shows a chart and a table |

Out of scope: user-built reports, exports beyond CSV of the visible table, drill-down into policies or claims, and any personal data.

## Consequences

- The dashboard, the API, and the MCP server always show the same numbers.
- Hosting costs nothing. All build effort stays small and limited to presentation.
- Any new chart that needs a new metric or filter must first be added to dbt and the API (ADR-003, ADR-004).
- Custom UI takes more work than an off-the-shelf BI tool. The tight scope above keeps that work bounded.
