"""Shared pytest fixtures.

Integration tests run against a THROWAWAY local Postgres (never Supabase). The
test DB URL is read from ``TEST_DATABASE_URL`` and MUST be local.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5433/factuscan_test",
)

# Safety (backend-runtime spec): never point tests at Supabase.
assert any(
    host in TEST_DATABASE_URL for host in ("localhost", "127.0.0.1", "@db:")
), "TEST_DATABASE_URL must target a local Postgres, not Supabase"

os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789-0123456789-abcdef")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")

# Test credentials (env-overridable; never a production secret).
TEST_USERNAME = os.getenv("TEST_USERNAME", "operator")
TEST_USER_PASSWORD = os.getenv("TEST_USER_PASSWORD", "local-test-password")

from app.core.database import get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models import albaran, user  # noqa: E402, F401  (register models)


@pytest.fixture(scope="session")
def engine():
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db(engine):
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture()
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def credentials():
    return {"username": TEST_USERNAME, "password": TEST_USER_PASSWORD}


@pytest.fixture()
def seeded_user(db):
    user = User(
        username=TEST_USERNAME,
        hashed_password=hash_password(TEST_USER_PASSWORD),
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture()
def auth_headers(client, seeded_user):
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": TEST_USERNAME, "password": TEST_USER_PASSWORD},
    )
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}
