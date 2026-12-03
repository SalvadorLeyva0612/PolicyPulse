#!/bin/sh
# Creates the PolicyPulse schemas and per-component roles for local development.
# Mirrors the role separation in ADR-007. In Azure, the same roles map to Managed Identities.
# The postgres image entrypoint may source this file, so it relies on ON_ERROR_STOP
# instead of `set -eu`, which would leak into the entrypoint shell.

psql -v ON_ERROR_STOP=1 \
  --username postgres \
  --dbname "$POSTGRES_DB" \
  -v ingestion_pw="$PP_INGESTION_PASSWORD" \
  -v dbt_pw="$PP_DBT_PASSWORD" \
  -v api_pw="$PP_API_PASSWORD" \
  -v db="$POSTGRES_DB" <<'SQL'
-- Login roles, one per component
CREATE ROLE pp_ingestion LOGIN PASSWORD :'ingestion_pw';
CREATE ROLE pp_dbt       LOGIN PASSWORD :'dbt_pw';
CREATE ROLE pp_api       LOGIN PASSWORD :'api_pw';

REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO pp_ingestion, pp_dbt, pp_api;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Ingestion owns raw and secure (ADR-002)
CREATE SCHEMA raw    AUTHORIZATION pp_ingestion;
CREATE SCHEMA secure AUTHORIZATION pp_ingestion;

-- dbt owns everything from staging onward (ADR-003)
CREATE SCHEMA staging      AUTHORIZATION pp_dbt;
CREATE SCHEMA intermediate AUTHORIZATION pp_dbt;
CREATE SCHEMA snapshots    AUTHORIZATION pp_dbt;
CREATE SCHEMA marts        AUTHORIZATION pp_dbt;
CREATE SCHEMA kpi          AUTHORIZATION pp_dbt;

-- dbt reads raw (never secure)
GRANT USAGE ON SCHEMA raw TO pp_dbt;
ALTER DEFAULT PRIVILEGES FOR ROLE pp_ingestion IN SCHEMA raw GRANT SELECT ON TABLES TO pp_dbt;

-- The API reads only kpi (ADR-004)
GRANT USAGE ON SCHEMA kpi TO pp_api;
ALTER DEFAULT PRIVILEGES FOR ROLE pp_dbt IN SCHEMA kpi GRANT SELECT ON TABLES TO pp_api;
SQL
