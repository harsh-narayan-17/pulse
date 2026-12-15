import re
from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response

from app.core.email import memory_sender

PASSWORD = "correct horse battery"
AUTH = "/api/v1/auth"


def register(
    client: TestClient, email: str = "claire@example.com", password: str = PASSWORD, **extra: Any
) -> Response:
    body = {"name": "Claire", "email": email, "password": password, "timezone": "Asia/Kolkata"}
    response = client.post(f"{AUTH}/register", json=body | extra)
    assert response.status_code == 201, response.text
    return response


def login(
    client: TestClient, email: str = "claire@example.com", password: str = PASSWORD
) -> Response:
    return client.post(f"{AUTH}/login", json={"email": email, "password": password})


def me(client: TestClient) -> Response:
    return client.get("/api/v1/users/me")


def last_email_token(path: str) -> str:
    """Extract the token from the most recent emailed link to `path`."""
    for message in reversed(memory_sender.outbox):
        if match := re.search(rf"{path}\?token=([\w-]+)", message.text):
            return match.group(1)
    raise AssertionError(f"no email containing {path}")


def error_code(response: Response) -> str:
    return str(response.json()["error"]["code"])
