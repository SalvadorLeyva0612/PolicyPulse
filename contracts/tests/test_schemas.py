import pandas as pd
import pandera.errors as pae
import pytest

from policypulse_contracts import DATASETS, POLICIES
from policypulse_contracts.schemas import (
    AgentSchema,
    BiometricSchema,
    ClaimSchema,
    ClaimTransactionSchema,
    PolicySchema,
)

PERSON_POLICY = {
    "transaction_id": "TX-0001",
    "policy_number": "AU-00000001",
    "transaction_type": "NEW_BUSINESS",
    "transaction_date": "2026-01-05",
    "effective_date": "2026-01-05",
    "term_start": "2026-01-05",
    "term_end": "2027-01-05",
    "renewal_of_policy_number": None,
    "policy_type": "INDIVIDUAL",
    "product_code": "AUTO-AMPLIA",
    "agent_code": "AG-001",
    "holder_type": "PERSON",
    "holder_name": "María López Hernández",
    "holder_curp": "LOHM850312MJCPRR09",
    "holder_rfc": "LOHM850312AB1",
    "holder_birth_date": "1985-03-12",
    "holder_email": "maria@example.com",
    "holder_phone": "3312345678",
    "holder_street": "Av. Juárez 100",
    "holder_city": "Guadalajara",
    "holder_state": "JAL",
    "holder_postal_code": "44100",
    "holder_country": "MX",
    "holder_nss": "12345678901",
    "holder_bank_clabe": "012320001234567891",
    "vin": "3VWFE21C04M000001",
    "plate": "JAL-1234",
    "vehicle_make": "Nissan",
    "vehicle_model": "Versa",
    "vehicle_model_year": 2022,
    "vehicle_use": "PRIVATE",
    "insured_value": 280000.0,
    "coverage_code": "DM",
    "premium": 6500.0,
}

COMPANY_POLICY = {
    **PERSON_POLICY,
    "transaction_id": "TX-0002",
    "policy_number": "AU-00000002",
    "policy_type": "FLEET",
    "holder_type": "COMPANY",
    "holder_name": "Transportes del Bajío SA de CV",
    "holder_curp": None,
    "holder_rfc": "TBA0101015A3",
    "holder_birth_date": None,
    "holder_nss": None,
    "vehicle_use": "COMMERCIAL",
}


def policies(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


def test_valid_person_and_company_policies_pass():
    PolicySchema.validate(policies(PERSON_POLICY, COMPANY_POLICY), lazy=True)


@pytest.mark.parametrize(
    "change",
    [
        {"holder_curp": "NOT-A-CURP"},
        {"holder_curp": None},  # persons need a CURP
        {"holder_rfc": "TBA0101015A3"},  # 12-char company RFC on a person
        {"vin": "3VWFE21C04M00000I"},  # I is not allowed in a VIN
        {"holder_postal_code": "4410"},
        {"holder_state": "XX"},
        {"coverage_code": "ZZ"},
        {"term_end": "2025-01-05"},
        {"transaction_type": "RENEWAL"},  # renewal without previous policy
    ],
)
def test_invalid_policy_rows_fail(change):
    with pytest.raises(pae.SchemaErrors):
        PolicySchema.validate(policies({**PERSON_POLICY, **change}), lazy=True)


def test_duplicate_business_key_fails():
    with pytest.raises(pae.SchemaErrors):
        PolicySchema.validate(policies(PERSON_POLICY, PERSON_POLICY), lazy=True)


def test_unknown_column_fails():
    with pytest.raises(pae.SchemaErrors):
        PolicySchema.validate(policies({**PERSON_POLICY, "extra": 1}), lazy=True)


def test_other_datasets_accept_valid_rows():
    AgentSchema.validate(
        pd.DataFrame(
            [
                {
                    "agent_code": "AG-001",
                    "agent_name": "Seguros Centro",
                    "channel": "AGENT",
                    "street": "Calle 5 de Mayo 20",
                    "city": "Puebla",
                    "state": "PUE",
                    "postal_code": "72000",
                    "country": "MX",
                    "active": True,
                }
            ]
        ),
        lazy=True,
    )
    ClaimSchema.validate(
        pd.DataFrame(
            [
                {
                    "claim_number": "SN-0001",
                    "coverage_code": "DM",
                    "policy_number": "AU-00000001",
                    "vin": "3VWFE21C04M000001",
                    "loss_date": "2026-02-01",
                    "report_date": "2026-02-02",
                    "close_date": None,
                    "status": "OPEN",
                    "cause": "COLLISION",
                    "loss_street": "Periférico Sur 500",
                    "loss_city": "Zapopan",
                    "loss_state": "JAL",
                    "loss_postal_code": "45010",
                    "loss_country": "MX",
                    "last_updated": "2026-02-02",
                }
            ]
        ),
        lazy=True,
    )
    ClaimTransactionSchema.validate(
        pd.DataFrame(
            [
                {
                    "claim_transaction_id": "CT-1",
                    "claim_number": "SN-0001",
                    "coverage_code": "DM",
                    "transaction_type": "RESERVE",
                    "transaction_date": "2026-02-02",
                    "amount": -500.0,
                },
                {
                    "claim_transaction_id": "CT-2",
                    "claim_number": "SN-0001",
                    "coverage_code": "DM",
                    "transaction_type": "PAYMENT",
                    "transaction_date": "2026-02-10",
                    "amount": 12000.0,
                },
            ]
        ),
        lazy=True,
    )
    BiometricSchema.validate(
        pd.DataFrame(
            [
                {
                    "artifact_id": "BIO-1",
                    "holder_id_type": "CURP",
                    "holder_id": "LOHM850312MJCPRR09",
                    "artifact_type": "SIGNATURE",
                    "mime_type": "image/png",
                    "content_base64": "iVBORw0KGgo=",
                    "captured_date": "2026-01-05",
                }
            ]
        ),
        lazy=True,
    )


def test_payment_must_be_positive():
    with pytest.raises(pae.SchemaErrors):
        ClaimTransactionSchema.validate(
            pd.DataFrame(
                [
                    {
                        "claim_transaction_id": "CT-1",
                        "claim_number": "SN-0001",
                        "coverage_code": "DM",
                        "transaction_type": "PAYMENT",
                        "transaction_date": "2026-02-10",
                        "amount": -1.0,
                    }
                ]
            ),
            lazy=True,
        )


def test_registry_sensitive_fields_exist_in_schemas():
    for dataset in DATASETS.values():
        assert set(dataset.business_key) <= set(dataset.columns), dataset.name
        assert dataset.sensitive <= set(dataset.columns), dataset.name


def test_visible_residence_fields_are_not_encrypted():
    assert "holder_state" not in POLICIES.sensitive
    assert "holder_country" not in POLICIES.sensitive
