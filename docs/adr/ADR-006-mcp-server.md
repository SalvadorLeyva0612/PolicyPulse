# ADR-006: Local MCP Server in C#

## Context

AI assistants must be able to query PolicyPulse KPIs safely. ADR-001 established that the MCP server calls the KPI API (ADR-004) and never connects to PostgreSQL. Costs must stay near zero, and every query should be attributable to a person.

## Decision

### Stack and transport

- Written in **C#** with the official **`ModelContextProtocol`** SDK. It lives in the same .NET solution as the API and shares its contract types.
- It runs **locally over stdio**, launched by the user's AI client (for example Claude Desktop or VS Code).
- Logs go to **stderr** only, because stdout is reserved for the MCP protocol.
- It is distributed as a **.NET tool**. The API base URL is set through configuration or an environment variable.

### Authentication

- The MCP server is registered in Entra ID as a **public client** app.
- It signs the user in with **MSAL.NET**, using the Windows broker (WAM) when available and device code otherwise. It then calls the API with the **user's own token**, which requires the `kpi.reader` role.
- The token cache is encrypted on disk with the MSAL cache extensions (DPAPI on Windows, Keychain on macOS).
- The MCP server stores no secrets and has no Managed Identity.

### Tools

All tools are read-only.

| Tool | Calls | Purpose |
|------|-------|---------|
| `list_kpis` | `GET /kpis` | List available KPIs with description, formula, and unit |
| `get_kpi` | `GET /kpis/{kpi}` | Return KPI values for a period, date range, filters, and optional `groupBy` |
| `list_dimension_values` | `GET /dimensions/{name}` | Return valid filter values, so the assistant does not invent states, products, or channels |

### Safety rules

- Tool parameters are **closed enums** or validated values that follow the API allow-list. There is no free-form SQL and no write operation.
- Responses are capped at **200 rows**. If a result is truncated, the response says so and suggests a narrower filter or a higher-level period.
- Every result includes `dataAsOf` and the KPI formula, so the assistant can cite where a number comes from.
- Personal data cannot be returned, because the `kpi` schema contains none (ADR-002, ADR-003).
- The API's rate limits apply to the MCP client through its own app registration (ADR-004).

## Consequences

- Hosting costs nothing, because the server runs on the user's machine.
- Each query is audited under the real user's identity in the API.
- Only users who install the tool locally can use it. Web-based assistants that require a remote MCP URL are not supported.
- A remote MCP over Streamable HTTP with OAuth is deferred to a later phase. The tool definitions can be reused unchanged.
