"""Canonical pandera schemas, one per source dataset.

Every input format (Excel, CSV, JSON, XML) is parsed into a DataFrame with exactly these
columns before validation. Optional fields must still be present as columns (null values).
Business rules that span datasets (for example "loss date within the policy term") belong in
dbt tests (ADR-008), not here.
"""

import pandas as pd
import pandera.pandas as pa
from pandera.typing.pandas import DataFrame, Series

from . import patterns as p
from .enums import (
    MX_STATES,
    BiometricType,
    Channel,
    ClaimCause,
    ClaimStatus,
    ClaimTransactionType,
    Coverage,
    HolderIdType,
    HolderType,
    PolicyType,
    TransactionType,
    VehicleUse,
    values,
)

_STATES = sorted(MX_STATES)


def _text(**kwargs) -> pa.Field:
    return pa.Field(str_length={"min_value": 1}, **kwargs)


class _CanonicalModel(pa.DataFrameModel):
    """Base for all source schemas: no unknown columns, values coerced to declared types."""

    class Config:
        strict = True
        coerce = True


class AgentSchema(_CanonicalModel):
    """`agents`: one row per agent or branch. Commercial addresses stay visible (ADR-003)."""

    agent_code: Series[str] = _text(unique=True)
    agent_name: Series[str] = _text()
    channel: Series[str] = pa.Field(isin=values(Channel))
    street: Series[str] = _text()
    city: Series[str] = _text()
    state: Series[str] = pa.Field(isin=_STATES)
    postal_code: Series[str] = pa.Field(str_matches=p.POSTAL_CODE)
    country: Series[str] = pa.Field(str_matches=p.COUNTRY)
    active: Series[bool]


class PolicySchema(_CanonicalModel):
    """`policies`: one row per policy transaction x vehicle x coverage (ADR-003)."""

    # Transaction
    transaction_id: Series[str] = _text()
    policy_number: Series[str] = _text()
    transaction_type: Series[str] = pa.Field(isin=values(TransactionType))
    transaction_date: Series[pd.Timestamp]
    effective_date: Series[pd.Timestamp]
    term_start: Series[pd.Timestamp]
    term_end: Series[pd.Timestamp]
    renewal_of_policy_number: Series[str] = pa.Field(nullable=True)
    policy_type: Series[str] = pa.Field(isin=values(PolicyType))
    product_code: Series[str] = _text()
    agent_code: Series[str] = _text()

    # Policyholder (sensitive: encrypted by ingestion, ADR-002)
    holder_type: Series[str] = pa.Field(isin=values(HolderType))
    holder_name: Series[str] = _text()
    holder_curp: Series[str] = pa.Field(nullable=True, str_matches=p.CURP)
    holder_rfc: Series[str] = pa.Field(str_matches=p.RFC)
    holder_birth_date: Series[pd.Timestamp] = pa.Field(nullable=True)
    holder_email: Series[str] = pa.Field(str_matches=p.EMAIL)
    holder_phone: Series[str] = pa.Field(str_matches=p.PHONE)
    holder_street: Series[str] = _text()
    holder_city: Series[str] = _text()
    holder_state: Series[str] = pa.Field(isin=_STATES)
    holder_postal_code: Series[str] = pa.Field(str_matches=p.POSTAL_CODE)
    holder_country: Series[str] = pa.Field(str_matches=p.COUNTRY)
    holder_nss: Series[str] = pa.Field(nullable=True, str_matches=p.NSS)
    holder_bank_clabe: Series[str] = pa.Field(nullable=True, str_matches=p.CLABE)

    # Vehicle
    vin: Series[str] = pa.Field(str_matches=p.VIN)
    plate: Series[str] = pa.Field(str_matches=p.PLATE)
    vehicle_make: Series[str] = _text()
    vehicle_model: Series[str] = _text()
    vehicle_model_year: Series[int] = pa.Field(ge=1980, le=2100)
    vehicle_use: Series[str] = pa.Field(isin=values(VehicleUse))
    insured_value: Series[float] = pa.Field(gt=0)

    # Coverage and premium (MXN, signed: cancellations are negative)
    coverage_code: Series[str] = pa.Field(isin=values(Coverage))
    premium: Series[float]

    class Config:
        unique = ["transaction_id", "vin", "coverage_code"]

    @pa.dataframe_check
    def term_end_after_start(cls, df: pd.DataFrame) -> Series[bool]:
        return df["term_end"] > df["term_start"]

    @pa.dataframe_check
    def person_has_curp_and_birth_date(cls, df: pd.DataFrame) -> Series[bool]:
        is_person = df["holder_type"] == HolderType.PERSON
        return ~is_person | (df["holder_curp"].notna() & df["holder_birth_date"].notna())

    @pa.dataframe_check
    def rfc_length_matches_holder_type(cls, df: pd.DataFrame) -> Series[bool]:
        expected = df["holder_type"].map({HolderType.PERSON: 13, HolderType.COMPANY: 12})
        return df["holder_rfc"].str.len() == expected

    @pa.dataframe_check
    def renewal_references_previous_policy(cls, df: pd.DataFrame) -> Series[bool]:
        is_renewal = df["transaction_type"] == TransactionType.RENEWAL
        return ~is_renewal | df["renewal_of_policy_number"].notna()


class ClaimSchema(_CanonicalModel):
    """`claims`: one row per claim x coverage, latest known state (ADR-003)."""

    claim_number: Series[str] = _text()
    coverage_code: Series[str] = pa.Field(isin=values(Coverage))
    policy_number: Series[str] = _text()
    vin: Series[str] = pa.Field(str_matches=p.VIN)
    loss_date: Series[pd.Timestamp]
    report_date: Series[pd.Timestamp]
    close_date: Series[pd.Timestamp] = pa.Field(nullable=True)
    status: Series[str] = pa.Field(isin=values(ClaimStatus))
    cause: Series[str] = pa.Field(isin=values(ClaimCause))
    # Loss address: stored encrypted; only loss_state stays visible (ADR-003)
    loss_street: Series[str] = _text()
    loss_city: Series[str] = _text()
    loss_state: Series[str] = pa.Field(isin=_STATES)
    loss_postal_code: Series[str] = pa.Field(str_matches=p.POSTAL_CODE)
    loss_country: Series[str] = pa.Field(str_matches=p.COUNTRY)
    last_updated: Series[pd.Timestamp]

    class Config:
        unique = ["claim_number", "coverage_code"]

    @pa.dataframe_check
    def closed_claims_have_close_date(cls, df: pd.DataFrame) -> Series[bool]:
        return (df["status"] != ClaimStatus.CLOSED) | df["close_date"].notna()


class ClaimTransactionSchema(_CanonicalModel):
    """`claim_transactions`: one row per claim financial movement (ADR-003)."""

    claim_transaction_id: Series[str] = _text(unique=True)
    claim_number: Series[str] = _text()
    coverage_code: Series[str] = pa.Field(isin=values(Coverage))
    transaction_type: Series[str] = pa.Field(isin=values(ClaimTransactionType))
    transaction_date: Series[pd.Timestamp]
    amount: Series[float]  # MXN

    @pa.dataframe_check
    def payments_and_recoveries_are_positive(cls, df: pd.DataFrame) -> Series[bool]:
        is_reserve = df["transaction_type"] == ClaimTransactionType.RESERVE
        return is_reserve | (df["amount"] > 0)


class BiometricSchema(_CanonicalModel):
    """`biometrics`: one row per signature or fingerprint (tier 2, ADR-002)."""

    artifact_id: Series[str] = _text(unique=True)
    holder_id_type: Series[str] = pa.Field(isin=values(HolderIdType))
    holder_id: Series[str] = _text()
    artifact_type: Series[str] = pa.Field(isin=values(BiometricType))
    mime_type: Series[str] = pa.Field(isin=["image/png", "image/jpeg", "image/svg+xml"])
    content_base64: Series[str] = pa.Field(str_matches=p.BASE64)
    captured_date: Series[pd.Timestamp]

    @pa.dataframe_check
    def holder_id_matches_type(cls, df: pd.DataFrame) -> Series[bool]:
        is_curp = df["holder_id_type"] == HolderIdType.CURP
        curp_ok = df["holder_id"].str.fullmatch(p.CURP.strip("^$"))
        rfc_ok = df["holder_id"].str.fullmatch(p.RFC.strip("^$"))
        return (is_curp & curp_ok) | (~is_curp & rfc_ok)


__all__ = [
    "AgentSchema",
    "BiometricSchema",
    "ClaimSchema",
    "ClaimTransactionSchema",
    "DataFrame",
    "PolicySchema",
]
