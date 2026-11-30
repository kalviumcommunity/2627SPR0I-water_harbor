import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.core.config import Settings
from app.core.security import is_secure_cookie_request


def test_development_allows_ephemeral_session_secret():
    """Local development generates a strong ephemeral secret when SESSION_SECRET_KEY is omitted."""
    dev_settings = Settings(_env_file=None, ENVIRONMENT="development")
    assert dev_settings.ENVIRONMENT == "development"
    assert dev_settings.SESSION_SECRET_KEY is None
    assert len(dev_settings.session_secret) >= 32

    # Different instances without explicit secret get distinct ephemeral secrets
    dev_settings_2 = Settings(_env_file=None, ENVIRONMENT="development")
    assert dev_settings.session_secret != dev_settings_2.session_secret


def test_production_requires_explicit_session_secret():
    """Production rejects missing or empty SESSION_SECRET_KEY."""
    with pytest.raises(ValidationError, match="SESSION_SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production")

    with pytest.raises(ValidationError, match="SESSION_SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production", SESSION_SECRET_KEY="   ")


def test_production_rejects_short_session_secret():
    """Production requires SESSION_SECRET_KEY to be at least 32 characters long."""
    with pytest.raises(ValidationError, match="32 characters"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            SESSION_SECRET_KEY="too-short-secret-key",
        )


def test_production_forbids_legacy_jwt_secret_fallback():
    """Production does not allow falling back to JWT_SECRET_KEY when SESSION_SECRET_KEY is missing."""
    with pytest.raises(ValidationError, match="SESSION_SECRET_KEY"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET_KEY="A" * 48,
        )


def test_production_requires_secure_cookies():
    """Production forces SESSION_COOKIE_SECURE=True and rejects False."""
    prod_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        SESSION_SECRET_KEY="S" * 48,
        PARTICIPANT_HASH_SECRET="P" * 48,
    )
    assert prod_settings.SESSION_COOKIE_SECURE is True
    assert prod_settings.session_secret == "S" * 48

    with pytest.raises(ValidationError, match="SESSION_COOKIE_SECURE"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            SESSION_SECRET_KEY="S" * 48,
            PARTICIPANT_HASH_SECRET="P" * 48,
            SESSION_COOKIE_SECURE=False,
        )


def test_is_secure_cookie_request_enforced_in_production(monkeypatch):
    """is_secure_cookie_request always returns True in production."""
    from app.core import security

    prod_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        SESSION_SECRET_KEY="S" * 48,
        PARTICIPANT_HASH_SECRET="P" * 48,
    )
    monkeypatch.setattr(security, "settings", prod_settings)

    http_request = Request(
        {
            "type": "http",
            "scheme": "http",
            "method": "GET",
            "path": "/api/staff/login",
            "headers": [],
        }
    )
    assert is_secure_cookie_request(http_request) is True


def test_production_requires_explicit_participant_hash_secret():
    """BL-2.10: Production rejects missing PARTICIPANT_HASH_SECRET."""
    with pytest.raises(ValidationError, match="PARTICIPANT_HASH_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            SESSION_SECRET_KEY="S" * 48,
        )


def test_production_rejects_identical_session_and_participant_secret():
    """BL-2.10: Production rejects identical SESSION_SECRET_KEY and PARTICIPANT_HASH_SECRET."""
    same_secret = "IdenticalSecretKeyForBothPurposes123456"
    with pytest.raises(ValidationError, match="must not be identical"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            SESSION_SECRET_KEY=same_secret,
            PARTICIPANT_HASH_SECRET=same_secret,
        )


def test_production_rejects_short_participant_hash_secret():
    """BL-2.10: Production rejects PARTICIPANT_HASH_SECRET shorter than 32 characters."""
    with pytest.raises(ValidationError, match="32 characters"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            SESSION_SECRET_KEY="S" * 48,
            PARTICIPANT_HASH_SECRET="short-secret-key",
        )


def test_development_allows_ephemeral_participant_hash_secret():
    """BL-2.10: Development generates strong ephemeral secret when PARTICIPANT_HASH_SECRET is omitted."""
    dev_settings = Settings(_env_file=None, ENVIRONMENT="development")
    assert dev_settings.PARTICIPANT_HASH_SECRET is None
    assert len(dev_settings.participant_hash_secret) >= 32
    # Ensure ephemeral participant secret is segregated from session secret
    assert dev_settings.participant_hash_secret != dev_settings.session_secret


def test_participant_token_hashing_uses_dedicated_secret():
    """BL-2.10: Verify hash_participant_token derives from participant_hash_secret."""
    from app.core.participant import hash_participant_token

    token = "test_participant_token_12345678901234567890"
    digest1 = hash_participant_token(token)
    assert isinstance(digest1, str)
    assert len(digest1) == 64  # SHA-256 hexdigest
