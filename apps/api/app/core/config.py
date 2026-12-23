from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr, field_validator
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
    owner_email: str = ""  # May see how the app works for everyone, without names or texts.

    # Lets other agents ask the places agent. It stays off without a key of 32 characters or more.
    a2a_key: SecretStr = SecretStr("")
    a2a_daily_messages: int = 20  # Shared by all agents together.
    # The backend's own address. Render sets the second name by itself.
    public_url: str = Field(
        "http://127.0.0.1:8000",
        validation_alias=AliasChoices("COGNIO_PUBLIC_URL", "RENDER_EXTERNAL_URL"),
    )

    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    @field_validator("database_url")
    @classmethod
    def choose_postgres_driver(cls, url: str) -> str:
        """Hosts give out "postgresql://" addresses, but SQLAlchemy also needs the driver's name."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url.removeprefix(prefix)
        return url

    @property
    def a2a_is_on(self) -> bool:
        return len(self.a2a_key.get_secret_value()) >= 32

    def is_owner(self, email: str) -> bool:
        return bool(email) and email.casefold() == self.owner_email.strip().casefold()

    def is_allowed(self, email: str) -> bool:
        allowed = {one.strip().casefold() for one in self.allowed_emails.split(",")}
        return bool(email) and email.casefold() in allowed


@lru_cache
def get_settings() -> Settings:
    """Build the settings once, then reuse the same object."""
    return Settings()
