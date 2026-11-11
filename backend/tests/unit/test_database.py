"""Tests for the Alembic production-host guard helper (S5)."""

from app.core.database import is_production_host


def test_detects_supabase_hosts():
    assert is_production_host("postgresql://u:p@db.abcdef.supabase.co:5432/postgres")
    assert is_production_host("postgresql://u:p@aws-0-eu-west-1.pooler.supabase.com:5432/postgres")


def test_detects_pooler_with_query_string():
    url = "postgresql://u:p@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=require"
    assert is_production_host(url)


def test_allows_local_and_non_supabase_hosts():
    assert not is_production_host("postgresql://u:p@localhost:5432/factuscan")
    assert not is_production_host("postgresql://u:p@db:5432/factuscan")
    assert not is_production_host("postgresql://u:p@example.com:5432/db")


def test_allows_supabase_suffix_only_at_host_end():
    # "supabase.co.evil.com" must NOT be treated as production.
    assert not is_production_host("postgresql://u:p@supabase.co.evil.com:5432/db")
