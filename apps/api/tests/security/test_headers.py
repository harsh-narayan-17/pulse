"""Security headers on every API response, and no caching of per-user data."""

from fastapi.testclient import TestClient

from tests.auth.helpers import register


def test_api_responses_carry_security_headers(client: TestClient) -> None:
    register(client)
    for response in (client.get("/api/v1/users/me"), client.get("/api/v1/nope")):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert response.headers["cache-control"] == "no-store"


def test_errors_and_health_checks_get_them_too(client: TestClient) -> None:
    assert client.get("/api/v1/users/me").headers["x-frame-options"] == "DENY"  # 401
    health = client.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert "cache-control" not in health.headers


def test_api_docs_still_load_their_assets(client: TestClient) -> None:
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers
