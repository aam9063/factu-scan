"""Unit tests for password hashing and JWT (S1)."""

import jwt
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_and_verify_password_roundtrip():
    hashed = hash_password("s3cret-password")
    assert hashed != "s3cret-password"
    assert verify_password("s3cret-password", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_create_and_decode_token_roundtrip():
    token = create_access_token(sub="user-123")
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"


def test_decode_rejects_tampered_token():
    token = create_access_token(sub="user-123")
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(tampered)


def test_decode_rejects_expired_token():
    token = create_access_token(sub="user-123", expires_minutes=-1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)
