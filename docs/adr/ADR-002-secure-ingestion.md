# ADR-002: Secure, Idempotent File Ingestion

## Context

PolicyPulse receives daily policy and claims files in Excel (`.xlsx`), CSV, JSON, and XML. The files contain sensitive personal data that must reach the database, including Mexican identifiers (CURP, RFC, NSS), contact details, banking information, digital signatures, and fingerprints. Under the LFPDPPP, biometric data is classed as sensitive personal data.

The project must run at near-zero cost. Open-source components are preferred unless the only open-source option requires hosting an always-on server.

## Decision

### Delivery

- Internal users upload files through an HTTPS **upload portal built with FastAPI** and hosted on Azure Container Apps, which scales to zero.
- Users sign in with Microsoft Entra ID through the built-in Container Apps authentication. External partner access is out of scope for the MVP.
- The portal validates the upload before storing it: source, real file type (magic bytes, not just the extension), size limit, and the encryption policy. Accepted files go to the Blob container `landing`. Rejected files go to `quarantine`.

### File-level encryption

- Senders may encrypt files with **OpenPGP** using the PolicyPulse public key. GnuPG or Kleopatra can do this.
- The encryption policy is **configurable per source**: `required` (the default) or `optional`. When a source requires encryption, unencrypted files are quarantined.
- The PGP private key is stored in **Azure Key Vault** and read through Managed Identity. Files are decrypted **in memory only**, and plaintext is never written to disk or Blob Storage.

### Parsing and validation

- One parser per format converts each file to a single canonical schema per domain (policies, claims). Validation uses pydantic or pandera.
- XML is parsed with `defusedxml`. Only `.xlsx` is accepted for Excel, so `.xls` and `.xlsm` are rejected.

### Idempotency

- `raw.ingestion_manifest` records the SHA-256 of each **decrypted** file, its source, its status, and its row counts. If a file hash has already been loaded, the file is skipped.
- Rows are upserted on business key plus effective date, so the same record arriving in different files never creates duplicates.

### Column-level encryption

All encryption uses the Python `cryptography` library: AES-256-GCM with envelope encryption, where data keys are protected by Key Vault keys. PostgreSQL never sees the keys.

| Tier | Fields | Storage |
|------|--------|---------|
| 1: Personal data | Phone, CURP, RFC, email, address, birth date, NSS, banking data (CLABE, account, card) | `<field>_enc` (AES-GCM) plus `<field>_hash` (keyed HMAC-SHA256) in the domain tables |
| 2: Biometrics and signatures | Digital signatures, fingerprints | `<field>_enc` only, stored in a separate `secure.biometric_artifacts` table with its own database role and its own Key Vault key |

- HMAC values allow joins and deduplication without decryption. Tier 2 has no HMAC because it is never used as a join key.
- Vehicle VIN and license plate are tier 1. The claim loss address is stored as `_enc` only, with no HMAC (ADR-003).
- Before encrypting, ingestion derives the following non-sensitive columns and stores them in clear:
  - country and state of residence, from the policyholder address;
  - age band at the start of each policy term, from the birth date;
  - state of loss, from the claim loss address.
- dbt models, marts, and the `kpi` schema use HMAC values only. They never select `_enc` columns.
- The .NET API and the MCP server read only the `kpi` schema, so they cannot return personal data by design.

### Transport and storage

- TLS 1.2 or later on every hop. PostgreSQL connections use `sslmode=verify-full`.
- Azure-managed encryption at rest is enabled for Blob Storage and PostgreSQL.

### Data

The project uses **synthetic data only**. No real personal data is loaded in any environment.

## Consequences

- Sensitive data is stored in the database but cannot be read by anyone holding only database access, including DBAs, backups, or SQL injection.
- Key Vault becomes a runtime dependency of the ingestion job. Key rotation requires re-encrypting data keys, but not the data itself.
- Exact-match lookups on encrypted fields are possible through their HMAC. Partial or range queries on those fields, such as birth-date ranges, are not. That is why ingestion derives analytical attributes, such as age band, before encrypting.
- Estimated cost: about USD 0 per month during the first 12 months while PostgreSQL B1ms is on the free tier, then about USD 15 per month. Docker images are published to GitHub Container Registry to avoid Azure Container Registry costs.
- Adding external partners later would require Entra guest accounts or a separate authentication flow.
