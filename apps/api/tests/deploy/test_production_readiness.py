"""Behaviour that only matters once deployed: the web-app proxy guard, real SMTP email,
the password-reset timing floor, error-monitoring scrubbing and production settings."""

import logging
import smtplib
import time
from typing import Any, ClassVar

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core import email as email_module
from app.core.config import Settings, get_settings
from app.core.email import EmailMessage, SmtpEmailSender
from app.core.logging import request_id_var
from app.core.monitoring import scrub
from tests.auth.helpers import register

SECRET = "s" * 40


# --- Proxy guard ---------------------------------------------------------------------


@pytest.fixture
def guarded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "proxy_secret", SECRET)


def test_api_refuses_requests_that_bypass_the_web_app(client: TestClient, guarded: None) -> None:
    for headers in ({}, {"X-Pulse-Proxy": "wrong"}, {"X-Pulse-Proxy": SECRET[:-1]}):
        response = client.post(
            "/api/v1/auth/login", json={"email": "a@b.co", "password": "x"}, headers=headers
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "proxy_required"
        assert response.json()["error"]["request_id"]


def test_proxied_requests_work_and_health_stays_open(client: TestClient, guarded: None) -> None:
    client.headers["X-Pulse-Proxy"] = SECRET
    register(client)
    assert client.get("/api/v1/users/me").status_code == 200
    del client.headers["X-Pulse-Proxy"]
    assert client.get("/health").status_code == 200  # Cloud Run probe and warm-up ping


def test_rate_limits_use_the_address_the_proxy_reports(client: TestClient, guarded: None) -> None:
    attempts = iter(range(100))

    def login(ip: str) -> int:
        # A new address each time, so only the per-IP limit can trigger.
        body = {"email": f"nobody{next(attempts)}@example.com", "password": "wrong-password-1"}
        headers = {"X-Pulse-Proxy": SECRET, "X-Pulse-Client-IP": ip}
        return client.post("/api/v1/auth/login", json=body, headers=headers).status_code

    # The per-IP login limit (20 per 5 minutes) applies to the reported address...
    statuses = [login("203.0.113.7") for _ in range(21)]
    assert statuses[-1] == 429
    # ...so other users behind the same proxy aren't locked out with it.
    assert login("198.51.100.4") == 401


def test_client_address_is_ignored_without_the_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    from starlette.requests import Request

    from app.core.rate_limit import client_ip

    def request(headers: dict[str, str]) -> Request:
        raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
        return Request({"type": "http", "headers": raw, "client": ("10.0.0.9", 1)})

    spoof = {"X-Pulse-Client-IP": "6.6.6.6"}
    assert client_ip(request(spoof)) == "10.0.0.9"  # no secret configured
    monkeypatch.setattr(get_settings(), "proxy_secret", SECRET)
    assert client_ip(request(spoof)) == "10.0.0.9"  # secret configured but not supplied
    assert client_ip(request(spoof | {"X-Pulse-Proxy": SECRET})) == "6.6.6.6"


# --- SMTP email ----------------------------------------------------------------------


class FakeSMTP:
    instances: ClassVar[list["FakeSMTP"]] = []
    fail_with: ClassVar[Exception | None] = None

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.calls: list[Any] = [("connect", host, port, timeout)]
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *_: object) -> None:
        self.calls.append("quit")

    def starttls(self, context: object) -> None:
        self.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        if FakeSMTP.fail_with:
            raise FakeSMTP.fail_with
        self.calls.append(("login", user, password))

    def send_message(self, message: Any) -> None:
        self.calls.append(("send", message))


@pytest.fixture
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.instances, FakeSMTP.fail_with = [], None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


def sender() -> SmtpEmailSender:
    return SmtpEmailSender(
        "smtp.gmail.com",
        587,
        "pulse.app@gmail.com",
        "app-password",
        "pulse.app@gmail.com",
        "Pulse",
        10,
    )


def test_smtp_sends_over_tls_after_logging_in(fake_smtp: type[FakeSMTP]) -> None:
    sender().send(EmailMessage(to="claire@example.com", subject="Hi", text="Body"))
    calls = fake_smtp.instances[0].calls
    assert calls[0] == ("connect", "smtp.gmail.com", 587, 10)
    assert calls[1] == "starttls"  # before credentials are sent
    assert calls[2] == ("login", "pulse.app@gmail.com", "app-password")
    message = calls[3][1]
    assert message["From"] == "Pulse <pulse.app@gmail.com>"
    assert message["To"] == "claire@example.com"
    assert message["Subject"] == "Hi"
    assert message["Message-ID"].endswith("@gmail.com>")
    assert message.get_content().strip() == "Body"


def test_smtp_failure_is_logged_not_raised(
    fake_smtp: type[FakeSMTP], caplog: pytest.LogCaptureFixture
) -> None:
    fake_smtp.fail_with = smtplib.SMTPAuthenticationError(535, b"bad credentials")
    with caplog.at_level(logging.ERROR):
        sender().send(EmailMessage(to="claire@example.com", subject="Reset", text="secret link"))
    record = caplog.records[-1]
    assert record.getMessage() == "Email could not be sent"
    assert "secret link" not in caplog.text


def test_sign_up_succeeds_when_email_is_down(
    client: TestClient, fake_smtp: type[FakeSMTP], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "email_backend", "smtp")
    monkeypatch.setattr(email_module, "_smtp_sender", None)
    fake_smtp.fail_with = OSError("network unreachable")
    register(client)
    assert client.get("/api/v1/users/me").json()["email_verified"] is False


# --- Password reset timing -----------------------------------------------------------


def test_reset_request_takes_the_same_time_either_way(
    client: TestClient, make_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, email="claire@example.com")
    monkeypatch.setattr(get_settings(), "password_reset_min_seconds", 0.4)
    anonymous = make_client()

    def timed(email: str) -> float:
        started = time.monotonic()
        response = anonymous.post("/api/v1/auth/password-reset/request", json={"email": email})
        assert response.status_code == 202
        return time.monotonic() - started

    assert timed("claire@example.com") >= 0.4
    assert timed("nobody@example.com") >= 0.4


# --- Error monitoring ----------------------------------------------------------------


def test_error_reports_carry_no_personal_data() -> None:
    token = request_id_var.set("req-123")
    try:
        event = scrub(
            {
                "request": {
                    "url": "https://api/x",
                    "cookies": {"pulse_access": "jwt"},
                    "data": {"password": "hunter2"},
                    "query_string": "token=reset-token",
                    "headers": {
                        "Cookie": "pulse_access=jwt",
                        "X-Pulse-Proxy": SECRET,
                        "X-Pulse-Client-IP": "203.0.113.7",
                        "User-Agent": "Safari",
                    },
                },
                "user": {"email": "claire@example.com"},
            }
        )
    finally:
        request_id_var.reset(token)
    assert event == {
        "request": {"url": "https://api/x", "headers": {"User-Agent": "Safari"}},
        "tags": {"request_id": "req-123"},
    }


# --- Production settings -------------------------------------------------------------

PRODUCTION: dict[str, Any] = {
    "environment": "production",
    "jwt_secret": "j" * 48,
    "cors_origins": ["https://pulse.vercel.app"],
    "proxy_secret": SECRET,
    "email_backend": "smtp",
    "smtp_username": "pulse.app@gmail.com",
    "smtp_password": "app-password",
}


def test_complete_production_settings_are_accepted() -> None:
    Settings(**PRODUCTION)


@pytest.mark.parametrize(
    "override",
    [
        {"proxy_secret": ""},
        {"proxy_secret": "short"},
        {"email_backend": "console"},  # would log reset links
        {"smtp_password": ""},
    ],
)
def test_incomplete_production_settings_are_refused(override: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Settings(**(PRODUCTION | override))


def test_production_hides_the_api_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    monkeypatch.setattr(get_settings(), "environment", "production")
    app = create_app()
    assert TestClient(app).get("/openapi.json").status_code == 404
    assert TestClient(app).get("/docs").status_code == 404


@pytest.mark.parametrize(
    ("given", "used"),
    [
        (
            "postgresql://u:p@ep-x.neon.tech/neondb?sslmode=require",
            "postgresql+psycopg://u:p@ep-x.neon.tech/neondb?sslmode=require",
        ),
        ("postgres://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql+psycopg://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
    ],
)
def test_provider_database_urls_are_accepted_as_given(given: str, used: str) -> None:
    assert Settings(database_url=given).database_url == used


# --- Serverless (several API copies) ------------------------------------------------------


def test_rate_limits_are_shared_between_api_copies() -> None:
    """Two limiter objects stand in for two serverless instances: they share one count."""
    from app.core.exceptions import RateLimitedError
    from app.core.rate_limit import RateLimiter

    first, second = RateLimiter(), RateLimiter()
    first.hit("shared", limit=3, window_seconds=60)
    second.hit("shared", limit=3, window_seconds=60)
    first.hit("shared", limit=3, window_seconds=60)
    with pytest.raises(RateLimitedError):
        second.hit("shared", limit=3, window_seconds=60)


def test_concurrent_hits_never_exceed_the_limit() -> None:
    import threading

    from app.core.exceptions import RateLimitedError
    from app.core.rate_limit import RateLimiter

    limit, attempts = 5, 20
    barrier = threading.Barrier(attempts)
    allowed: list[bool] = []

    def attempt() -> None:
        copy = RateLimiter()  # each thread is its own "instance"
        barrier.wait()
        try:
            copy.hit("burst", limit=limit, window_seconds=60)
            allowed.append(True)
        except RateLimitedError:
            allowed.append(False)

    threads = [threading.Thread(target=attempt) for _ in range(attempts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert allowed.count(True) == limit
    assert allowed.count(False) == attempts - limit


def test_failed_requests_still_count_towards_the_limit(client: TestClient) -> None:
    """Hits commit on their own, so a request that errors (wrong password) still counts."""
    from tests.auth.helpers import login, register

    register(client)
    for _ in range(10):
        assert login(client, password="wrong password!").status_code == 401
    assert login(client).status_code == 429


def test_pooled_neon_urls_disable_prepared_statements() -> None:
    from app.core.database import connect_args

    pooled = "postgresql+psycopg://u:p@ep-x-pooler.us-east-1.aws.neon.tech/db"
    direct = "postgresql+psycopg://u:p@ep-x.us-east-1.aws.neon.tech/db"
    assert connect_args(pooled)["prepare_threshold"] is None
    assert "prepare_threshold" not in connect_args(direct)


def test_vercel_entry_point_exposes_the_app() -> None:
    import index  # apps/api/index.py, which Vercel loads

    assert index.app.title
