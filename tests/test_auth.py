import time

import pytest

from app.domain.errors import AuthenticationError
from app.domain.models import User
from app.services.auth import (
    create_token, decode_token, hash_password, verify_password,
)


def make_user():
    return User(username="hr.user", password_hash=hash_password("hr12345"),
                role="user", departments=["hr"])


def test_password_hash_roundtrip():
    stored = hash_password("secret123")
    assert stored != "secret123"
    assert verify_password("secret123", stored)
    assert not verify_password("wrong", stored)


def test_token_carries_role_and_departments():
    payload = decode_token(create_token(make_user(), "key", 60), "key")
    assert payload["sub"] == "hr.user"
    assert payload["departments"] == ["hr"]


def test_token_rejects_wrong_secret_and_tampering():
    token = create_token(make_user(), "key", 60)
    with pytest.raises(AuthenticationError):
        decode_token(token, "other-key")
    head, payload, signature = token.split(".")
    with pytest.raises(AuthenticationError):
        decode_token(head + "." + payload + "x." + signature, "key")


def test_expired_token_is_rejected(monkeypatch):
    token = create_token(make_user(), "key", 60)
    real_time = time.time
    monkeypatch.setattr("app.services.auth.time.time", lambda: real_time() + 7200)
    with pytest.raises(AuthenticationError):
        decode_token(token, "key")
