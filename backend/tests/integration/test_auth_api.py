"""Integration tests for auth endpoints (S1)."""

import pytest

from app.core.security import hash_password
from app.models.user import User


@pytest.fixture()
def seeded_user(db):
    user = User(username="operator", hashed_password=hash_password("correct-horse-battery"))
    db.add(user)
    db.flush()
    return user


def test_login_success_returns_token(client, seeded_user):
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": "operator", "password": "correct-horse-battery"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] == 43200


def test_login_wrong_password_returns_401(client, seeded_user):
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": "operator", "password": "wrong"},
    )
    assert resp.status_code == 401


def test_unknown_user_and_wrong_password_same_401_body(client, seeded_user):
    wrong_pw = client.post(
        "/api/v1/auth/login",
        data={"username": "operator", "password": "wrong"},
    )
    unknown = client.post(
        "/api/v1/auth/login",
        data={"username": "ghost", "password": "whatever"},
    )
    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()


def test_protected_route_without_token_401(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_auth_me_with_valid_token(client, seeded_user):
    login = client.post(
        "/api/v1/auth/login",
        data={"username": "operator", "password": "correct-horse-battery"},
    )
    token = login.json()["access_token"]
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["username"] == "operator"


def test_no_refresh_or_register_endpoints(client):
    assert client.post("/api/v1/auth/refresh").status_code == 404
    assert client.post("/api/v1/auth/register").status_code == 404
