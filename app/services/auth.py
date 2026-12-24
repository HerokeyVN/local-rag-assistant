"""Password hashing (PBKDF2) and JWT issuing/verification (HS256).

JWT is implemented on the standard library with a strict algorithm check:
the header must say HS256 and the signature must match, otherwise the
token is rejected. Claims carry role and departments, never secrets.
"""

import base64
import hashlib
import hmac
import json
import os
import time

from app.domain.errors import AuthenticationError

PBKDF2_ROUNDS = 210_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2${PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, rounds, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def create_token(user, secret: str, expire_minutes: int) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": user.username,
        "role": user.role,
        "departments": user.departments,
        "iat": now,
        "exp": now + expire_minutes * 60,
    }
    signing_input = (
        _b64encode(json.dumps(header).encode())
        + "."
        + _b64encode(json.dumps(payload).encode())
    )
    signature = hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256)
    return signing_input + "." + _b64encode(signature.digest())


def decode_token(token: str, secret: str) -> dict:
    try:
        header_part, payload_part, signature_part = token.split(".")
        header = json.loads(_b64decode(header_part))
        if header.get("alg") != "HS256":
            raise AuthenticationError("Unsupported token algorithm")
        signing_input = header_part + "." + payload_part
        expected = hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256)
        if not hmac.compare_digest(_b64encode(expected.digest()), signature_part):
            raise AuthenticationError("Invalid token signature")
        payload = json.loads(_b64decode(payload_part))
    except AuthenticationError:
        raise
    except Exception:
        raise AuthenticationError("Malformed token")
    if payload.get("exp", 0) < int(time.time()):
        raise AuthenticationError("Token has expired")
    return payload
