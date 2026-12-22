from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings, read from environment variables prefixed with COGNIO_."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="COGNIO_", extra="ignore")

    app_name: str = "Cognio AI"
    environment: str = "development"
    ollama_base_url: str = "http://localhost:11434"


@lru_cache
def get_settings() -> Settings:
    """Build the settings once, then reuse the same object."""
    return Settings()
