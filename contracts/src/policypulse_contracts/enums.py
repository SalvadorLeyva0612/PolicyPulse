"""Closed value sets shared by every source dataset."""

from enum import StrEnum


class TransactionType(StrEnum):
    NEW_BUSINESS = "NEW_BUSINESS"
    ENDORSEMENT = "ENDORSEMENT"
    RENEWAL = "RENEWAL"
    CANCELLATION = "CANCELLATION"


class PolicyType(StrEnum):
    INDIVIDUAL = "INDIVIDUAL"
    FLEET = "FLEET"


class HolderType(StrEnum):
    PERSON = "PERSON"  # persona física
    COMPANY = "COMPANY"  # persona moral


class VehicleUse(StrEnum):
    PRIVATE = "PRIVATE"
    COMMERCIAL = "COMMERCIAL"


class Coverage(StrEnum):
    CIVIL_LIABILITY = "RC"  # responsabilidad civil
    MATERIAL_DAMAGE = "DM"  # daños materiales
    TOTAL_THEFT = "RT"  # robo total
    OCCUPANT_MEDICAL = "GM"  # gastos médicos ocupantes


class Channel(StrEnum):
    AGENT = "AGENT"
    BROKER = "BROKER"
    BRANCH = "BRANCH"
    DIRECT = "DIRECT"


class ClaimStatus(StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


class ClaimCause(StrEnum):
    COLLISION = "COLLISION"
    THEFT = "THEFT"
    GLASS = "GLASS"
    WEATHER = "WEATHER"
    OTHER = "OTHER"


class ClaimTransactionType(StrEnum):
    RESERVE = "RESERVE"  # signed reserve change
    PAYMENT = "PAYMENT"  # positive amount paid
    RECOVERY = "RECOVERY"  # positive amount recovered (salvage, subrogation)


class HolderIdType(StrEnum):
    CURP = "CURP"
    RFC = "RFC"


class BiometricType(StrEnum):
    SIGNATURE = "SIGNATURE"
    FINGERPRINT = "FINGERPRINT"


# ISO 3166-2:MX subdivision codes, without the "MX-" prefix.
MX_STATES: frozenset[str] = frozenset(
    {
        "AGU",
        "BCN",
        "BCS",
        "CAM",
        "CHP",
        "CHH",
        "CMX",
        "COA",
        "COL",
        "DUR",
        "GUA",
        "GRO",
        "HID",
        "JAL",
        "MEX",
        "MIC",
        "MOR",
        "NAY",
        "NLE",
        "OAX",
        "PUE",
        "QUE",
        "ROO",
        "SLP",
        "SIN",
        "SON",
        "TAB",
        "TAM",
        "TLA",
        "VER",
        "YUC",
        "ZAC",
    }
)


def values(enum: type[StrEnum]) -> list[str]:
    return [member.value for member in enum]
