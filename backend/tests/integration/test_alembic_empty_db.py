"""Integration test: alembic upgrade head on an empty DB reproduces the schema (S5, 8.3)."""

import pathlib
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

ADMIN_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent.parent


def test_alembic_upgrade_head_reproduces_schema(monkeypatch):
    dbname = f"factuscan_mig_test_{uuid.uuid4().hex[:8]}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")

    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{dbname}"'))

    try:
        db_url = f"postgresql://postgres:postgres@localhost:5433/{dbname}"
        monkeypatch.setenv("DATABASE_URL", db_url)
        monkeypatch.setenv("SECRET_KEY", "x" * 32)
        monkeypatch.setenv("GEMINI_API_KEY", "x")

        cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        command.upgrade(cfg, "head")

        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {"albaranes", "users", "alembic_version"} <= tables

        albaran_cols = {c["name"] for c in inspector.get_columns("albaranes")}
        assert {
            "id",
            "fecha",
            "remitente",
            "departamento_remitente",
            "destinatario",
            "departamento_destinatario",
            "mercancia",
            "bultos",
            "kilos",
            "expedicion",
            "tipo_envio",
            "hospital",
            "hoja",
            "codigo_tipo",
            "confianza_ocr",
            "created_at",
        } <= albaran_cols
        engine.dispose()
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{dbname}"'))
        admin.dispose()
