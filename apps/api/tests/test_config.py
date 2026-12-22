import pytest

from app.core.config import Settings


@pytest.mark.parametrize("prefix", ["postgres://", "postgresql://"])
def test_hosted_postgres_addresses_get_a_driver(prefix):
    settings = Settings(_env_file=None, database_url=f"{prefix}me:pw@host/db?sslmode=require")

    assert settings.database_url == "postgresql+psycopg://me:pw@host/db?sslmode=require"


def test_sqlite_addresses_are_unchanged():
    url = "sqlite+aiosqlite:///./cognio.db"

    assert Settings(_env_file=None, database_url=url).database_url == url
