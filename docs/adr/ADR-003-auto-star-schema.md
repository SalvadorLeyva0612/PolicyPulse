# ADR-003: Auto Insurance Star Schema and Weekly KPIs

## Context

PolicyPulse models **auto insurance** (Autos), covering both **individual policies** and **fleet policies** (flotillas: one policy, many vehicles). The KPIs are written premium, earned premium, loss ratio, claim frequency, claim severity, retention, and average claim settlement time. They refresh **weekly**. Files are ingested daily (ADR-002).

Data visibility rules:

- Personal data belonging to the **policyholder** stays encrypted (ADR-002, tiers 1 and 2).
- **Commercial addresses** (agents, branches) stay visible.
- **Claim loss addresses** are not visible. They are stored encrypted (tier 1, `_enc` only), and only the **state** where the loss happened is visible.
- The policyholder's **country and state of residence** and **age band** may be shown. Ingestion derives them before encrypting the source fields (ADR-002).

## Decision

### dbt layers

| Layer | Schema | Purpose |
|-------|--------|---------|
| Staging | `staging` | 1:1 cleanup of `raw` tables: types, naming, deduplication. Uses HMAC values and never `_enc` columns |
| Intermediate | `intermediate` | Business rules: premium proration by day, exposure, renewal linkage, claim lifecycle |
| Marts | `marts` | Star schema (`dim_*`, `fct_*`) |
| KPI | `kpi` | The governed contract that the API reads. It is the only place KPI formulas live |

### Policies and vehicles

- A policy covers **one or more vehicles**. `dim_policy.policy_type` is either `individual` or `fleet`.
- Vehicles are added to or removed from a fleet through endorsements, which are policy transactions at vehicle level.
- Premium and claims are tracked by vehicle and coverage (for example civil liability, material damage, total theft, occupant medical expenses).
- A policyholder can be a person (`persona física`) or a company (`persona moral`). Age band only applies to people.

### Fact tables

| Fact | Grain |
|------|-------|
| `fct_policy_transactions` | One row per policy transaction (new business, endorsement, renewal, cancellation) per **vehicle** per coverage. Written premium is signed, so cancellations and vehicle removals are negative |
| `fct_premium_earned_daily` | One row per policy, **vehicle**, coverage, and day in force. Holds earned premium and earned exposure (1/365 vehicle-year per day) |
| `fct_claims` | One row per claim per coverage (claim feature), linked to the **vehicle** involved. Holds loss date, report date, close date, status, cause, and state of loss |
| `fct_claim_transactions` | One row per claim financial movement: reserve change, payment, or recovery |

### Dimensions

| Dimension | Key attributes | Notes |
|-----------|---------------|-------|
| `dim_date` | date, ISO week, month, quarter, year | Weeks follow ISO 8601 (Monday to Sunday) |
| `dim_policy` | policy number, `policy_type` (individual or fleet), fleet size band, term dates, `renewal_of_policy_key` | Renewal link is used for retention |
| `dim_policyholder` | HMAC key (from CURP, or RFC for companies), person or company, country of residence, state of residence | SCD2 through dbt snapshots. No personal data in clear |
| `dim_vehicle` | HMAC key (from VIN), make, model, model year, use type (private, commercial), insured value band | VIN and license plate are stored encrypted (tier 1) |
| `dim_coverage` | coverage code and name | |
| `dim_product` | product and plan | |
| `dim_channel` | channel, agent or branch, **commercial address** (visible) | |
| `dim_geography` | country, state | Shared by residence and state of loss |
| `dim_claim_cause` | collision, theft, glass, weather, other | |
| `dim_claim_status` | open, reopened, closed | |

### Age band

- Ingestion calculates the policyholder's age **at the start of each policy term** and stores only the band.
- Bands: `18-25`, `26-35`, `36-45`, `46-55`, `56-65`, `66+`. Companies have `n/a`.
- The band is stored on the policy-term facts rather than on `dim_policyholder`. That way it is fixed for each term and does not create a new SCD2 version every birthday.

### KPI definitions

KPIs use a **calendar-period basis**: each movement is counted in the week its transaction date falls in.

| KPI | Numerator | Denominator |
|-----|-----------|-------------|
| Written premium | Σ signed premium from `fct_policy_transactions` | n/a |
| Earned premium | Σ earned premium from `fct_premium_earned_daily` | n/a |
| Loss ratio | Σ incurred loss (payments + reserve changes − recoveries) | Earned premium |
| Frequency (per 1,000 vehicle-years) | Claims reported × 1,000 | Earned exposure (vehicle-years, so fleets count every vehicle) |
| Severity | Σ paid loss on claims closed in the period | Claims closed in the period |
| Retention | Policies renewed | Policies expiring in the period (policy level; a renewed fleet counts once) |
| Avg. settlement time (days) | Σ days from report to close, for claims closed in the period | Claims closed in the period |

### KPI contract

- `kpi.kpi_weekly` stores **additive components** (numerators and denominators) at the grain ISO week × product × coverage × channel × policy type × state of residence × age band. It also stores the calculated ratios.
- `kpi.kpi_monthly`, `kpi.kpi_quarterly`, and `kpi.kpi_yearly` are dbt models that sum the components and then recalculate the ratios. Ratios are never averaged.
- `kpi.kpi_definitions` holds the name, description, formula, and unit of each KPI. The API and MCP use it to describe KPIs to clients.
- The API only filters and selects from `kpi`. It never computes a formula.

### Schedule

- Ingestion runs daily.
- `dbt build` (models plus tests) runs **weekly**, every Monday, after the previous ISO week's ingestion has finished.

## Consequences

- Rollups to any grain stay mathematically correct because ratios are always recalculated from summed components.
- Calendar-basis KPIs are stable once a week has closed, except for late corrections. Accident-period (cohort) loss analysis and IBNR estimation are out of scope for the MVP.
- Vehicle-level grain makes fleets and individual policies comparable through exposure in vehicle-years. It also increases row counts in `fct_premium_earned_daily`. This is acceptable at synthetic-data volumes; if it grows, aggregate to weekly in `intermediate`.
- Retention is measured per policy, not per vehicle. Vehicle-level retention for fleets can be added later.
- Analytics by policyholder attributes are limited to country, state of residence, age band, and person or company.
- Claim loss location analysis is limited to the state of loss.
