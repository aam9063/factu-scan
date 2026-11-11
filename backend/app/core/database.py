"""Database engine and session management.

Per backend-runtime spec (S5): the backend connects DIRECTLY to the existing
Supabase-hosted Postgres as a Postgres role (never PostgREST / anon key).

The engine is created lazily so that importing this module (e.g. from
``alembic/env.py`` or a unit test that only needs ``is_production_host``)
does not require ``DATABASE_URL`` to be set. Fail-fast still happens the
moment the app needs a connection, via ``get_settings()``.
"""

from urllib.parse import urlparse

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings

_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def is_production_host(database_url: str) -> bool:
    """True when the URL targets the hosted Supabase Postgres.

    Used by ``alembic/env.py`` to block destructive migrations against
    production unless ``ALEMBIC_ALLOW_PROD=1``.
    """
    host = (urlparse(database_url).hostname or "").lower()
    return host.endswith(".supabase.co") or host.endswith(".pooler.supabase.com")


def get_engine() -> Engine:
    """Return the process-wide SQLAlchemy engine, creating it on first use."""
    global _engine
    if _engine is None:
        _engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    return _engine


def get_session_local() -> sessionmaker:
    """Return the configured ``sessionmaker``, creating it on first use."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(), autoflush=False, expire_on_commit=False
        )
    return _SessionLocal


def get_db():
    """FastAPI dependency yielding a session, closed after the request."""
    db = get_session_local()()
    try:
        yield db
    finally:
        db.close()
