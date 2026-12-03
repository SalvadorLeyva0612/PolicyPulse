"""Registry of source datasets: schema, business key, and sensitive-field classification.

Ingestion uses this registry to decide how each column is stored (ADR-002):
- tier1: encrypted (`<field>_enc`) plus HMAC (`<field>_hash`)
- enc_only: encrypted only (`<field>_enc`), no HMAC
- tier2: encrypted only, stored in `secure.biometric_artifacts` with a separate key
- derived: non-sensitive columns computed from sensitive ones before encryption
Every other column is stored in clear.
"""

from dataclasses import dataclass, field

import pandera.pandas as pa

from .schemas import (
    AgentSchema,
    BiometricSchema,
    ClaimSchema,
    ClaimTransactionSchema,
    PolicySchema,
)


@dataclass(frozen=True)
class Dataset:
    name: str
    schema: type[pa.DataFrameModel]
    business_key: tuple[str, ...]
    tier1: tuple[str, ...] = ()
    enc_only: tuple[str, ...] = ()
    tier2: tuple[str, ...] = ()
    derived: dict[str, str] = field(default_factory=dict)

    @property
    def columns(self) -> list[str]:
        return list(self.schema.to_schema().columns)

    @property
    def sensitive(self) -> frozenset[str]:
        return frozenset(self.tier1 + self.enc_only + self.tier2)


AGENTS = Dataset(
    name="agents",
    schema=AgentSchema,
    business_key=("agent_code",),
)

POLICIES = Dataset(
    name="policies",
    schema=PolicySchema,
    business_key=("transaction_id", "vin", "coverage_code"),
    tier1=(
        "holder_curp",
        "holder_rfc",
        "holder_birth_date",
        "holder_email",
        "holder_phone",
        "holder_street",
        "holder_city",
        "holder_postal_code",
        "holder_nss",
        "holder_bank_clabe",
        "vin",
        "plate",
    ),
    enc_only=("holder_name",),
    # holder_state and holder_country are not listed above, so they stay in clear (ADR-003).
    derived={"holder_age_band": "age from holder_birth_date at term_start; n/a for companies"},
)

CLAIMS = Dataset(
    name="claims",
    schema=ClaimSchema,
    business_key=("claim_number", "coverage_code"),
    tier1=("vin",),
    enc_only=("loss_street", "loss_city", "loss_postal_code"),
)

CLAIM_TRANSACTIONS = Dataset(
    name="claim_transactions",
    schema=ClaimTransactionSchema,
    business_key=("claim_transaction_id",),
)

BIOMETRICS = Dataset(
    name="biometrics",
    schema=BiometricSchema,
    business_key=("artifact_id",),
    tier1=("holder_id",),
    tier2=("content_base64",),
)

DATASETS: dict[str, Dataset] = {
    d.name: d for d in (AGENTS, POLICIES, CLAIMS, CLAIM_TRANSACTIONS, BIOMETRICS)
}
