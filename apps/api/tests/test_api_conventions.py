"""Cross-cutting API behaviour: error envelope, validation, request ids, pagination."""

import json
import logging
from collections.abc import Iterator

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.dependencies import DbSession
from app.common.pagination import Page, PageParamsDep, paginate
from app.common.schemas import APIInput, APIModel
from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import JsonFormatter, RequestIdFilter, request_id_var
from app.modules.users.models import User
from tests.factories import make_user


class EchoIn(APIInput):
    name: str


class UserOut(APIModel):
    name: str


probe = APIRouter(prefix="/_probe")


@probe.get("/not-found")
def raise_not_found() -> None:
    raise NotFoundError("Routine not found.")


@probe.get("/conflict")
def raise_conflict() -> None:
    raise ConflictError(details={"field": "name"})


@probe.get("/crash")
def crash() -> None:
    raise RuntimeError("boom")


@probe.post("/echo")
def echo(body: EchoIn) -> dict[str, str]:
    return {"name": body.name}


@probe.get("/users", response_model=Page[UserOut])
def list_users(db: DbSession, page: PageParamsDep) -> Page[UserOut]:
    items, total = paginate(db, select(User).order_by(User.name), page)
    return Page.build([UserOut.model_validate(u) for u in items], total, page)


@pytest.fixture
def probe_client(app: FastAPI) -> Iterator[TestClient]:
    app.include_router(probe)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_app_error_envelope(probe_client: TestClient) -> None:
    response = probe_client.get("/_probe/not-found")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["message"] == "Routine not found."
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_app_error_details(probe_client: TestClient) -> None:
    response = probe_client.get("/_probe/conflict")
    assert response.status_code == 409
    assert response.json()["error"]["details"] == {"field": "name"}


def test_unknown_route_uses_envelope(probe_client: TestClient) -> None:
    response = probe_client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_method_not_allowed_uses_envelope(probe_client: TestClient) -> None:
    response = probe_client.delete("/health")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_validation_error_envelope(probe_client: TestClient) -> None:
    response = probe_client.post("/_probe/echo", json={"name": "ok", "unexpected": 1})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["loc"] == ["body", "unexpected"]


def test_input_strings_are_trimmed(probe_client: TestClient) -> None:
    response = probe_client.post("/_probe/echo", json={"name": "  Read  "})
    assert response.json() == {"name": "Read"}


def test_unhandled_error_is_hidden(
    probe_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = probe_client.get("/_probe/crash")
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "An unexpected error occurred.",
        "request_id": response.headers["X-Request-ID"],
    }
    assert "boom" not in response.text
    assert any(record.exc_info for record in caplog.records)


def test_incoming_request_id_is_reused(probe_client: TestClient) -> None:
    response = probe_client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"


def test_unsafe_request_id_is_replaced(probe_client: TestClient) -> None:
    response = probe_client.get("/health", headers={"X-Request-ID": "bad id\nwith newline"})
    assert response.headers["X-Request-ID"] != "bad id\nwith newline"
    assert len(response.headers["X-Request-ID"]) == 32


def test_pagination(probe_client: TestClient, db: Session) -> None:
    for name in ["Cara", "Ana", "Ben"]:
        make_user(db, name=name)
    response = probe_client.get("/_probe/users", params={"limit": 2, "offset": 1})
    assert response.status_code == 200
    assert response.json() == {
        "items": [{"name": "Ben"}, {"name": "Cara"}],
        "total": 3,
        "limit": 2,
        "offset": 1,
    }


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_pagination_bounds(probe_client: TestClient, params: dict[str, int]) -> None:
    response = probe_client.get("/_probe/users", params=params)
    assert response.status_code == 422


def test_json_log_format_includes_request_id_and_extras() -> None:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hello %s", ("you",), None)
    record.status_code = 201
    token = request_id_var.set("req-1")
    try:
        RequestIdFilter().filter(record)
        payload = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert payload["message"] == "hello you"
    assert payload["severity"] == "INFO"
    assert payload["request_id"] == "req-1"
    assert payload["status_code"] == 201
