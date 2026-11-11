import pytest
from pydantic import ValidationError


def test_missing_required_env_var_fails_fast(monkeypatch):
    """backend-runtime spec: missing required var MUST fail startup with a clear error."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.chdir("/tmp")  # avoid picking up a real .env file

    from app.core.config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    missing_fields = {err["loc"][0] for err in exc_info.value.errors()}
    assert missing_fields == {"database_url", "secret_key", "gemini_api_key"}


def test_cors_origins_list_splits_and_trims(monkeypatch):
    from app.core.config import Settings

    settings = Settings(
        _env_file=None,
        database_url="postgresql://x",
        secret_key="s",
        gemini_api_key="g",
        cors_origins="http://localhost:5173, https://factuscan.example.com ,,",
    )

    assert settings.cors_origins_list == [
        "http://localhost:5173",
        "https://factuscan.example.com",
    ]
