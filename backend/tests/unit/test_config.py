import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings


def test_allowed_origins_parsed_from_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:3000, https://app.example.test")
    settings = Settings(_env_file=None)
    assert settings.allowed_origins == ["http://localhost:3000", "https://app.example.test"]


def test_rejects_non_async_database_driver() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://u:p@h/db")


def test_production_rejects_placeholder_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, app_env="production", jwt_secret_key=SecretStr("replace_me"))


def test_production_accepts_strong_secret_and_disables_docs() -> None:
    settings = Settings(_env_file=None, app_env="production", jwt_secret_key=SecretStr("x" * 48))
    assert settings.docs_enabled is False


def test_secrets_are_not_revealed_in_repr() -> None:
    settings = Settings(_env_file=None, gemini_api_key=SecretStr("super-secret-key-value"))
    assert "super-secret-key-value" not in repr(settings)
    assert "super-secret-key-value" not in str(settings.model_dump())
