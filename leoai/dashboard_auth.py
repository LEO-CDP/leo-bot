import hashlib
import hmac
import secrets


EXECUTIVE_ROLE_CODES = {
    "CEO": 900,
    "Director": 700,
    "Sales": 600,
}
EXECUTIVE_CODE_ROLES = {
    code: role for role, code in EXECUTIVE_ROLE_CODES.items()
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
        return EXECUTIVE_ROLE_CODES[role]
    except KeyError as exc:
        raise ValueError("Role must be CEO, Director, or Sales.") from exc
