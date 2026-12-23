"""The Module 2 endpoints.

The tests that matter most here are the ones asserting that a client *cannot*
render these figures as measurements: every quantity carries SIMULATED
provenance, and a photon-number-splitting session reports `missed_by_qber_rule`
so a dashboard can show where the blueprint's criterion would have been wrong.
"""

from __future__ import annotations

import json

import pytest

# These are API tests: without the API stack there is nothing to exercise.
# Declared at module level so the file is skipped at collection rather than
# erroring once per test in the training environment, which has no FastAPI
# (ADR-0002).
pytest.importorskip("fastapi")
pytest.importorskip("pydantic_settings")

SESSION_URL = "/api/security/qkd/session"
CURVE_URL = "/api/security/qkd/key-rate-curve"
ROUND_URL = "/api/security/federated/round"


@pytest.fixture
def real_client(tmp_path, monkeypatch):
    """A client backed by the real adapters, with a recorded federated run."""
    from fastapi.testclient import TestClient

    from app.config import AdapterSet, get_settings
    from app.main import create_app

    monkeypatch.setenv("QDT_ADAPTERS", AdapterSet.REAL.value)
    get_settings.cache_clear()
    with TestClient(create_app()) as client:
        yield client
    get_settings.cache_clear()


class TestQKDSession:
    def test_an_honest_session_is_accepted(self, client):
        response = client.post(SESSION_URL, json={"distance_km": 50.0, "pulses": 3_000_000})
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["secure"] is True
        assert data["aborted"] is False
        assert data["abort_reason"] is None

    def test_every_quantity_is_labelled_simulated(self, client):
        data = client.post(SESSION_URL, json={}).json()["data"]
        for field in ("distance_km", "pulses", "qber", "y1_lower", "e1_upper", "key_rate"):
            assert data[field]["provenance"] in {"simulated", "synthetic"}, field

    def test_every_quantity_carries_a_note(self, client):
        """The label is never the only warning a reader gets."""
        data = client.post(SESSION_URL, json={}).json()["data"]
        for field in ("qber", "key_rate", "y1_lower", "e1_upper"):
            assert data[field]["note"], field

    def test_the_response_carries_a_run(self, client):
        body = client.post(SESSION_URL, json={}).json()
        assert body["run"]["run_id"]
        assert body["run"]["git_sha"]
        assert body["run"]["adapters"] in {"fake", "real"}

    def test_the_run_is_actually_recorded(self, client):
        """RunMeta claims traceability; the row must exist for that to be true."""
        from sqlalchemy import select

        from app.db.models import Run
        from app.db.session import session_scope

        run_id = client.post(SESSION_URL, json={}).json()["run"]["run_id"]
        with session_scope() as session:
            stored = session.execute(select(Run).where(Run.id == run_id)).scalar_one_or_none()
            assert stored is not None
            assert stored.model_version == "bb84-decoy-v1"

    def test_identical_requests_replay_identically(self, real_client):
        payload = {"distance_km": 50.0, "pulses": 3_000_000, "attack": None}
        first = real_client.post(SESSION_URL, json=payload).json()["data"]
        second = real_client.post(SESSION_URL, json=payload).json()["data"]
        assert first["qber"]["value"] == second["qber"]["value"]
        assert first["key_rate"]["value"] == second["key_rate"]["value"]

    def test_intercept_resend_aborts_on_qber(self, real_client):
        data = real_client.post(
            SESSION_URL,
            json={"distance_km": 50.0, "pulses": 3_000_000, "attack": "intercept_resend"},
        ).json()["data"]
        assert data["aborted"] is True
        assert data["qber"]["value"] > 0.11
        assert data["qber_rule_would_abort"] is True
        assert data["missed_by_qber_rule"] is False
        assert "intercept-resend" in data["interpretation"]

    def test_pns_aborts_without_raising_qber(self, real_client):
        """ADR-0006, at the API boundary.

        A client rendering only QBER would show this session as healthy. The
        response therefore states, in three separate fields, that it is not.
        """
        data = real_client.post(
            SESSION_URL,
            json={"distance_km": 50.0, "pulses": 3_000_000, "attack": "pns"},
        ).json()["data"]
        assert data["aborted"] is True
        assert data["pns_flagged"] is True
        assert data["qber"]["value"] < 0.11
        assert data["qber_rule_would_abort"] is False
        assert data["missed_by_qber_rule"] is True

    def test_the_pns_interpretation_names_the_right_detector(self, real_client):
        data = real_client.post(
            SESSION_URL, json={"pulses": 3_000_000, "attack": "pns"}
        ).json()["data"]
        assert "decoy" in data["interpretation"].lower()
        assert "would have accepted" in data["interpretation"]

    def test_the_beam_splitter_is_not_an_abort(self, real_client):
        data = real_client.post(
            SESSION_URL, json={"pulses": 3_000_000, "attack": "beam_splitter"}
        ).json()["data"]
        assert data["aborted"] is False

    def test_a_distant_link_fails_below_the_qber_threshold(self, real_client):
        """The second case the blueprint's rule gets wrong: no attacker at all."""
        # Needs ~2e8 pulses before the decoy estimate has enough detections at
        # this distance, otherwise the session aborts for want of data rather
        # than on the physics -- which would not test the claim.
        data = real_client.post(
            SESSION_URL, json={"distance_km": 200.0, "pulses": 500_000_000}
        ).json()["data"]
        assert data["aborted"] is True
        assert "insufficient_detections" not in (data["abort_reason"] or "")
        assert data["qber"]["value"] < 0.11
        assert data["missed_by_qber_rule"] is True

    def test_an_unknown_attack_is_rejected(self, client):
        response = client.post(SESSION_URL, json={"attack": "mind_reading"})
        assert response.status_code == 415
        assert "mind_reading" in json.dumps(response.json())

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("distance_km", -1.0),
            ("distance_km", 10_000.0),
            ("pulses", 10),
            ("pulses", 10_000_000_000_000),
        ],
    )
    def test_out_of_range_parameters_are_rejected(self, client, field, value):
        response = client.post(SESSION_URL, json={field: value})
        assert response.status_code == 422

    def test_unknown_fields_are_rejected(self, client):
        """QDTModel forbids extras, so a typo fails loudly rather than silently."""
        response = client.post(SESSION_URL, json={"distnace_km": 50.0})
        assert response.status_code == 422

    def test_fake_adapters_label_their_output_synthetic(self, client):
        data = client.post(SESSION_URL, json={}).json()["data"]
        assert data["qber"]["note"]
        assert "fixture" in data["qber"]["note"] or "simulated" in data["qber"]["note"]


class TestKeyRateCurve:
    def test_it_returns_a_curve(self, client):
        response = client.get(CURVE_URL)
        assert response.status_code == 200
        points = response.json()["data"]["points"]
        assert len(points) > 5

    def test_the_rate_falls_with_distance_while_it_is_positive(self, client):
        """Monotonic only in the secure regime.

        Past the cutoff the rate is negative and its magnitude is not
        meaningful: the error-correction leak saturates as H2(QBER) approaches 1
        while the gain keeps falling, so the two terms can cross back over. What
        matters is the sign, which is asserted separately.
        """
        points = client.get(CURVE_URL).json()["data"]["points"]
        rates = [p["key_rate"]["value"] for p in points if p["secure"]]
        assert len(rates) > 5
        assert rates == sorted(rates, reverse=True)

    def test_security_never_comes_back_once_lost(self, client):
        points = client.get(CURVE_URL).json()["data"]["points"]
        flags = [p["secure"] for p in points]
        assert flags == sorted(flags, reverse=True), "secure -> insecure must be one-way"

    def test_distances_are_ascending(self, client):
        points = client.get(CURVE_URL).json()["data"]["points"]
        distances = [point["distance_km"]["value"] for point in points]
        assert distances == sorted(distances)

    def test_it_reports_where_the_link_dies(self, client):
        data = client.get(CURVE_URL).json()["data"]
        assert data["cutoff_low_km"] is not None
        assert data["cutoff_high_km"] is not None
        assert data["cutoff_low_km"]["value"] < data["cutoff_high_km"]["value"]

    def test_the_cutoff_qber_is_below_the_blueprint_threshold(self, client):
        """The curve itself demonstrates why the abort criterion changed."""
        data = client.get(CURVE_URL).json()["data"]
        assert data["qber_at_cutoff"]["value"] < 0.11

    def test_truncating_the_range_drops_the_cutoff(self, client):
        data = client.get(CURVE_URL, params={"max_distance_km": 100.0}).json()["data"]
        assert all(point["secure"] for point in data["points"])
        assert data["cutoff_high_km"] is None

    def test_every_point_is_labelled_simulated(self, client):
        points = client.get(CURVE_URL).json()["data"]["points"]
        for point in points:
            for field in ("transmittance", "gain_signal", "qber", "key_rate"):
                assert point[field]["provenance"] == "simulated"

    def test_the_note_names_the_abort_criterion(self, client):
        assert "key rate" in client.get(CURVE_URL).json()["data"]["note"]

    @pytest.mark.parametrize("value", [-1.0, 5.0, 10_000.0])
    def test_an_out_of_range_distance_is_rejected(self, client, value):
        assert client.get(CURVE_URL, params={"max_distance_km": value}).status_code == 422


class TestFederatedRound:
    def test_it_serves_the_recorded_run(self, real_client):
        response = real_client.get(ROUND_URL, params={"round_id": "latest"})
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["source"].startswith("recorded:")

    def test_the_metric_is_derived_not_simulated(self, real_client):
        """These come from real BUSI scans, unlike every QKD figure."""
        data = real_client.get(ROUND_URL).json()["data"]
        assert data["global_metric"]["provenance"] == "derived"
        assert data["accepted_clients"]["provenance"] == "derived"

    def test_the_metric_says_it_is_not_clinically_validated(self, real_client):
        data = real_client.get(ROUND_URL).json()["data"]
        assert "not clinically validated" in data["global_metric"]["note"]

    def test_the_attacked_condition_shows_a_rejection(self, real_client):
        data = real_client.get(ROUND_URL, params={"eve": True}).json()["data"]
        assert data["rejected_clients"]["value"] >= 1.0
        assert data["rejected_reasons"]

    def test_the_rejection_reason_names_the_client(self, real_client):
        data = real_client.get(ROUND_URL, params={"eve": True}).json()["data"]
        assert any("hospital" in reason for reason in data["rejected_reasons"])

    def test_the_note_says_it_is_not_computed_live(self, real_client):
        note = real_client.get(ROUND_URL).json()["data"]["note"]
        assert "not computed per request" in note

    def test_the_fake_adapter_labels_its_source_synthetic(self, client):
        data = client.get(ROUND_URL).json()["data"]
        assert data["source"] == "synthetic:fake-adapter"


class TestRouteRegistration:
    def test_the_endpoints_are_documented(self, client):
        schema = client.get("/api/openapi.json").json()
        for path in (SESSION_URL, CURVE_URL, ROUND_URL):
            assert path in schema["paths"], path

    def test_they_are_tagged_for_the_security_panel(self, client):
        schema = client.get("/api/openapi.json").json()
        assert "security" in schema["paths"][CURVE_URL]["get"]["tags"]
