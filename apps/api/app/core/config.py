from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings, read from environment variables prefixed with COGNIO_."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="COGNIO_", extra="ignore")

    app_name: str = "Cognio AI"
    environment: str = "development"
    web_origin: str = "http://localhost:3000"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"


@lru_cache
def get_settings() -> Settings:
    """Build the settings once, then reuse the same object."""
    return Settings()
