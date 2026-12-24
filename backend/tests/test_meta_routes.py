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


# -- model artefacts -----------------------------------------------------------


def test_ready_omits_the_artifact_check_for_fake_adapters(client) -> None:
    """Fixture adapters need no checkpoints, so the check would be noise."""
    body = client.get("/api/ready").json()
    names = {check["name"] for check in body["checks"]}
    assert "model_artifacts" not in names


def test_ready_reports_missing_checkpoints_rather_than_claiming_readiness(
    monkeypatch, tmp_path
) -> None:
    """A fresh checkout has no model files. Reporting ready and then failing on
    the first real request is the failure mode this check exists to prevent."""
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("QDT_ADAPTERS", "real")
    monkeypatch.setenv("QDT_DATA_ROOT", str(tmp_path))
    get_settings.cache_clear()

    with TestClient(create_app()) as real_client:
        response = real_client.get("/api/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["ready"] is False
    check = next(c for c in body["checks"] if c["name"] == "model_artifacts")
    assert check["ok"] is False
    assert get_settings().segmenter_name in check["detail"]
    assert get_settings().classifier_name in check["detail"]


def test_every_implemented_module_accounts_for_its_artefacts() -> None:
    """A module claimed implemented either names the artefact /ready must find,
    or is explicitly recorded as needing none, with a reason.

    Both halves matter. Without the first, /ready cannot tell whether a module
    can actually serve. Without the second, a module that genuinely forgot its
    checkpoint would be indistinguishable from one that legitimately has no
    file to load.
    """
    from app.adapters.registry import REAL_AVAILABLE
    from app.routers.meta import (
        ARTEFACT_FREE_MODULES,
        NON_ADAPTER_MODULES,
        REQUIRED_ARTEFACTS,
    )

    for name, available in REAL_AVAILABLE.items():
        if not available:
            continue
        declared = (name in REQUIRED_ARTEFACTS) + (name in ARTEFACT_FREE_MODULES)
        assert declared == 1, (
            f"{name} is claimed real but appears in "
            f"{declared} of the two artefact maps; it must appear in exactly one"
        )

    for name, reason in ARTEFACT_FREE_MODULES.items():
        assert reason.strip(), f"{name} must say why it needs no artefact"

    # A module is adapter-backed or deliberately not; never both, never neither.
    # /api/meta reported the twin as unimplemented for all of Milestone 6
    # because its probe sat in a map that answered the wrong question.
    overlap = set(REAL_AVAILABLE) & set(NON_ADAPTER_MODULES)
    assert not overlap, f"{sorted(overlap)} claim both an adapter and no adapter"

    for name, reason in NON_ADAPTER_MODULES.items():
        assert reason.strip(), f"{name} must say why it has no adapter"
