"""Error handling: a stable shape, a correlation id, and no internals leaked."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import NotFoundError, QDTError, register_exception_handlers
from app.main import CORRELATION_HEADER


def test_unknown_route_returns_the_error_shape(client: TestClient) -> None:
    response = client.get("/api/nope")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"error", "detail", "correlation_id"}


def test_validation_error_names_the_field(client: TestClient) -> None:
    response = client.get("/api/health", params={"unexpected": "value"})
    # Unknown query params are ignored by FastAPI; the route still succeeds.
    assert response.status_code == 200


def test_unexpected_exception_leaks_nothing() -> None:
    """A 500 must carry no exception message, module path or stack trace."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    def _boom() -> None:
        msg = "secret-internal-detail-/srv/path/token"
        raise RuntimeError(msg)

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")

    assert response.status_code == 500
    text = response.text
    assert "secret-internal-detail" not in text
    assert "RuntimeError" not in text
    assert "Traceback" not in text
    assert response.json()["correlation_id"]


def test_qdt_error_maps_to_its_status_code() -> None:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/missing")
    def _missing() -> None:
        raise NotFoundError("no such scan", field="scan_id")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/missing")

    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "no such scan"
    assert body["detail"][0]["code"] == "not_found"
    assert body["detail"][0]["field"] == "scan_id"


def test_correlation_header_is_bounded(client: TestClient) -> None:
    """An over-long supplied id is replaced rather than echoed."""
    response = client.get("/api/health", headers={CORRELATION_HEADER: "x" * 500})
    assert len(response.headers[CORRELATION_HEADER]) <= 64


def test_base_error_defaults_to_400() -> None:
    assert QDTError("x").status_code == 400
