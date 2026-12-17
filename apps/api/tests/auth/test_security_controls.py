from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

from app.core.config import INSECURE_DEV_SECRET, Settings
from app.core.exceptions import RateLimitedError
from app.core.rate_limit import RateLimiter, client_ip
from tests.auth.helpers import AUTH, PASSWORD, error_code, login, register

# --- Rate limiting -----------------------------------------------------------------------


def test_login_is_rate_limited_per_account(client: TestClient) -> None:
    register(client)
    for _ in range(10):
        assert login(client, password="wrong password!").status_code == 401
    response = login(client, password=PASSWORD)
    assert response.status_code == 429
    assert error_code(response) == "rate_limited"
    assert int(response.headers["Retry-After"]) > 0


def test_registration_is_rate_limited_per_ip(client: TestClient) -> None:
    for i in range(10):
        register(client, email=f"user{i}@example.com")
    response = client.post(
        f"{AUTH}/register", json={"name": "x", "email": "late@example.com", "password": PASSWORD}
    )
    assert response.status_code == 429


def test_sliding_window() -> None:
    now = [1000.0]
    limiter = RateLimiter(clock=lambda: now[0])
    for _ in range(3):
        limiter.hit("k", limit=3, window_seconds=60)
    with pytest.raises(RateLimitedError):
        limiter.hit("k", limit=3, window_seconds=60)
    limiter.hit("other", limit=3, window_seconds=60)  # keys are independent
    now[0] += 61
    limiter.hit("k", limit=3, window_seconds=60)


def _request(xff: str | None, peer: str = "10.0.0.9") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_client_ip_honours_only_trusted_hops(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config

    spoofed_chain = "6.6.6.6, 203.0.113.7, 10.1.1.1"
    monkeypatch.setattr(config.get_settings(), "forwarded_hops", 0)
    assert client_ip(_request(spoofed_chain)) == "10.0.0.9"
    monkeypatch.setattr(config.get_settings(), "forwarded_hops", 2)
    # Two trusted proxies: the client is the second entry from the right, never the
    # attacker-controlled leftmost value.
    assert client_ip(_request(spoofed_chain)) == "203.0.113.7"


# --- Cross-site request forgery ----------------------------------------------------------


def test_untrusted_origin_cannot_make_state_changes(client: TestClient) -> None:
    response = client.post(
        f"{AUTH}/login",
        json={"email": "a@example.com", "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert error_code(response) == "origin_not_allowed"


def test_trusted_origin_and_safe_methods_allowed(client: TestClient) -> None:
    register(client)
    trusted = client.post(f"{AUTH}/refresh", headers={"Origin": "http://localhost:3000"})
    assert trusted.status_code == 204
    read = client.get("/api/v1/users/me", headers={"Origin": "https://evil.example"})
    assert read.status_code == 200  # reads are not state-changing; CORS protects the body


# --- Configuration -----------------------------------------------------------------------


# Everything else production requires, so each test isolates one setting.
COMPLETE_PRODUCTION: dict[str, Any] = {
    "environment": "production",
    "jwt_secret": "x" * 48,
    "cors_origins": ["https://pulse.example"],
    "proxy_secret": "p" * 40,
    "email_backend": "smtp",
    "smtp_username": "pulse.app@gmail.com",
    "smtp_password": "app-password",
}


def test_production_requires_real_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(**(COMPLETE_PRODUCTION | {"jwt_secret": INSECURE_DEV_SECRET}))
    with pytest.raises(ValidationError):
        Settings(**(COMPLETE_PRODUCTION | {"jwt_secret": "too-short"}))
    settings = Settings(**COMPLETE_PRODUCTION)
    assert settings.secure_cookies is True
    assert Settings(environment="development").secure_cookies is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"cors_origins": ["*"]},
        {"cors_origins": ["http://pulse.example"]},
        {"cors_origins": ["https://pulse.example", "*"]},
        {"cors_origins": ["https://pulse.example"], "cookie_secure": False},
    ],
)
def test_production_refuses_unsafe_cors_and_cookies(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Settings(**(COMPLETE_PRODUCTION | overrides))


def test_development_allows_local_http_origins() -> None:
    assert Settings(environment="development").cors_origins == ["http://localhost:3000"]
