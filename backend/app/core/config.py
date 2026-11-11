"""Application settings, loaded exclusively from environment variables.

Per backend-runtime spec ("Configuration via Environment Variables"): the
system MUST fail fast at startup with a clear error if a required variable
is missing. pydantic-settings raises ValidationError from BaseSettings when a
required field has no value and no default — that IS the fail-fast behavior,
so no extra try/except is added here.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str
    gemini_api_key: str
    access_token_expire_minutes: int = 720
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


def get_settings() -> Settings:
    return Settings()
