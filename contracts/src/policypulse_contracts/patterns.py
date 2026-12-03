"""Format patterns for Mexican identifiers and other structured fields.

These check format only (shape of the value), not that the identifier was really issued.
"""

# Two-letter state codes used inside a CURP (NE = born abroad).
_CURP_STATES = "|".join(
    (
        "AS BC BS CC CL CM CS CH DF DG GT GR HG JC MC MN MS "
        "NT NL OC PL QT QR SP SL SR TC TS TL VZ YN ZS NE"
    ).split()
)

CURP = (
    r"^[A-Z][AEIOUX][A-Z]{2}\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[HM]"
    rf"({_CURP_STATES})[B-DF-HJ-NP-TV-Z]{{3}}[A-Z\d]\d$"
)
RFC_PERSON = r"^[A-ZÑ&]{4}\d{6}[A-Z\d]{3}$"  # 13 characters
RFC_COMPANY = r"^[A-ZÑ&]{3}\d{6}[A-Z\d]{3}$"  # 12 characters
RFC = r"^[A-ZÑ&]{3,4}\d{6}[A-Z\d]{3}$"
NSS = r"^\d{11}$"
CLABE = r"^\d{18}$"
PHONE = r"^\d{10}$"
POSTAL_CODE = r"^\d{5}$"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
VIN = r"^[A-HJ-NPR-Z0-9]{17}$"  # ISO 3779: no I, O, Q
PLATE = r"^[A-Z0-9-]{5,10}$"
COUNTRY = r"^[A-Z]{2}$"  # ISO 3166-1 alpha-2
BASE64 = r"^[A-Za-z0-9+/]+={0,2}$"
