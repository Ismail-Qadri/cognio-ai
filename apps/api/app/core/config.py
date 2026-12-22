from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings, read from environment variables prefixed with COGNIO_."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="COGNIO_", extra="ignore")

    app_name: str = "Cognio AI"
    environment: str = "development"
    database_url: str = "sqlite+aiosqlite:///./cognio.db"

    google_client_id: str = ""
    session_secret: SecretStr = SecretStr("")
    # Emails that may use the app, separated by commas.
    allowed_emails: str = ""
    daily_messages: int = 30

    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    def is_allowed(self, email: str) -> bool:
        allowed = {one.strip().casefold() for one in self.allowed_emails.split(",")}
        return bool(email) and email.casefold() in allowed


@lru_cache
def get_settings() -> Settings:
    """Build the settings once, then reuse the same object."""
    return Settings()
