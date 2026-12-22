"""Health, readiness and metadata endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import APP_VERSION


def test_health_is_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == APP_VERSION
    assert body["adapters"] == "fake"


def test_health_returns_a_correlation_id(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.headers["X-Correlation-ID"]


def test_supplied_correlation_id_is_echoed(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Correlation-ID": "abc123"})
    assert response.headers["X-Correlation-ID"] == "abc123"


def test_readiness_reports_each_check(client: TestClient) -> None:
    response = client.get("/api/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is True
    names = {check["name"] for check in body["checks"]}
    assert names == {"database", "data_root", "adapters"}


def test_meta_lists_all_five_provenance_terms(client: TestClient) -> None:
    body = client.get("/api/meta").json()
    values = [term["value"] for term in body["provenance_terms"]]
    assert values == ["measured", "derived", "simulated", "synthetic", "illustrative"]


def test_only_measured_needs_no_badge(client: TestClient) -> None:
    body = client.get("/api/meta").json()
    no_badge = [t["value"] for t in body["provenance_terms"] if not t["requires_badge"]]
    assert no_badge == ["measured"]


def test_meta_does_not_claim_unimplemented_modules(client: TestClient) -> None:
    """No module may report itself implemented while its adapter is a fake."""
    body = client.get("/api/meta").json()
    assert body["modules"], "expected the module list to be populated"
    for module in body["modules"]:
        if not module["real_available"]:
            assert module["claim_status"] == "planned", (
                f"{module['name']} has no real implementation but claims "
                f"{module['claim_status']!r}"
            )


def test_meta_carries_the_disclaimer(client: TestClient) -> None:
    body = client.get("/api/meta").json()
    disclaimer = body["disclaimer"].lower()
    assert "not a medical device" in disclaimer
    assert "simulation" in disclaimer


def test_render_budget_is_a_labelled_quantity(client: TestClient) -> None:
    budget = client.get("/api/meta").json()["render_budget"]
    assert budget["provenance"] in {
        "measured",
        "derived",
        "simulated",
        "synthetic",
        "illustrative",
    }
    assert budget["unit"] == "triangles"
    assert budget["value"] == 8000.0


def test_openapi_schema_builds(client: TestClient) -> None:
    """A malformed response model breaks schema generation, not just a request."""
    response = client.get("/api/openapi.json")
    assert response.status_code == 200
    assert "Provenance" in response.json()["components"]["schemas"]
