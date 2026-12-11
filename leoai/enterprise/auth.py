import hashlib
import hmac
import secrets


EXECUTIVE_ROLE_CODES = {
    "Super Admin": 1000,
    "CEO / Executive": 900,
    "Business Director": 700,
    "Sales": 600,
    "PR, Branding & Marketing": 550,
    "HR": 500,
    "IT & Security": 450,
    "Finance": 400,
    "Accounting": 350,
    "Legal & Compliance": 300,
    "Office Administration": 250,
    "Business Partner": 200,
}
EXECUTIVE_CODE_ROLES = {
    code: role for role, code in EXECUTIVE_ROLE_CODES.items()
}
EXECUTIVE_ROLE_ORDER = tuple(EXECUTIVE_ROLE_CODES)
EXECUTIVE_ROLE_ALIASES = {
    "ceo": "CEO / Executive",
    "ceo / executive": "CEO / Executive",
    "ceo_executive": "CEO / Executive",
    "director": "Business Director",
    "business director": "Business Director",
    "business_director": "Business Director",
    "sales": "Sales",
    "marketing & sales": "PR, Branding & Marketing",
    "pr, branding & marketing": "PR, Branding & Marketing",
    "pr_branding_marketing": "PR, Branding & Marketing",
    "hr & office admin": "HR",
    "hr": "HR",
    "it & security": "IT & Security",
    "it_security": "IT & Security",
    "super admin": "Super Admin",
    "superadmin": "Super Admin",
    "super_admin": "Super Admin",
    "finance": "Finance",
    "accounting": "Accounting",
    "legal": "Legal & Compliance",
    "legal & compliance": "Legal & Compliance",
    "legal_compliance": "Legal & Compliance",
    "office admin": "Office Administration",
    "office administration": "Office Administration",
    "office_admin": "Office Administration",
    "office_administration": "Office Administration",
    "business partner": "Business Partner",
    "business_partner": "Business Partner",
}
PASSWORD_ALGORITHM = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 390_000


def hash_password(password: str, salt: str | None = None) -> str:
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")
    salt = salt or secrets.token_hex(16)
    encoded = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_ITERATIONS,
    )
    return (
        f"{PASSWORD_ALGORITHM}${PASSWORD_ITERATIONS}"
        f"${salt}${encoded.hex()}"
    )


def verify_password(password: str, encoded: str | None) -> bool:
    if not encoded:
        return False
    try:
        algorithm, raw_iterations, salt, expected = encoded.split("$", 3)
        iterations = int(raw_iterations)
    except (TypeError, ValueError):
        return False
    if algorithm != PASSWORD_ALGORITHM or iterations < 100_000:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(actual, expected)


def executive_role_from_code(role_code: int) -> str:
    return EXECUTIVE_CODE_ROLES.get(role_code, "Unknown")


def executive_role_code(role: str) -> int:
    try:
        normalized = EXECUTIVE_ROLE_ALIASES.get(role.strip().casefold(), role)
        return EXECUTIVE_ROLE_CODES[normalized]
    except KeyError as exc:
        allowed = ", ".join(EXECUTIVE_ROLE_ORDER)
        raise ValueError(f"Role must be one of: {allowed}.") from exc
