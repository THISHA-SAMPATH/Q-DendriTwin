"""The Module 2 adapters, and their contract with the rest of the app."""

from __future__ import annotations

import json

import pytest

from app.adapters.protocols import QKDProtocol, StrategyProtocol
from app.adapters.qkd import FedAvgStrategy, SimulatedQKD
from app.errors import AdapterUnavailableError


class TestSimulatedQKD:
    @pytest.fixture
    def adapter(self) -> SimulatedQKD:
        return SimulatedQKD()

    def test_it_satisfies_the_protocol(self, adapter):
        assert isinstance(adapter, QKDProtocol)

    def test_an_honest_session_is_not_aborted(self, adapter):
        result = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack=None)
        assert not result.aborted
        assert result.key_rate > 0.0
        assert result.abort_reason is None

    def test_it_never_reports_synthetic_output(self, adapter):
        # The simulation is real code computing real GLLP bounds; what is
        # simulated is the physics, which the schema labels SIMULATED rather
        # than SYNTHETIC. The distinction is the point of the taxonomy.
        result = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack=None)
        assert result.pulses == 3_000_000
        assert result.distance_km == 50.0

    def test_intercept_resend_is_flagged_by_qber(self, adapter):
        result = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack="intercept_resend")
        assert result.aborted
        assert result.qber > 0.11
        assert not result.pns_flagged

    def test_pns_is_flagged_without_raising_qber(self, adapter):
        honest = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack=None)
        result = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack="pns")
        assert result.aborted
        assert result.pns_flagged
        assert result.qber < 0.11
        # The single-photon bound collapses by orders of magnitude. Under finite
        # sampling it does not always reach exactly zero: the few decoy clicks
        # that do arrive can leave a tiny positive yield, and the bound is then
        # ruled vacuous by its error term reaching 1/2 instead. Either route is
        # a correct detection, so the assertion is on the collapse, not on which
        # of the two bounds hit its limit first.
        assert result.y1_lower < honest.y1_lower / 100.0
        assert result.e1_upper >= 0.5 or result.y1_lower == 0.0

    def test_the_beam_splitter_is_not_an_abort(self, adapter):
        result = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack="beam_splitter")
        assert not result.aborted

    def test_identical_requests_replay_identically(self, adapter):
        first = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack=None)
        second = adapter.exchange(distance_km=50.0, pulses=3_000_000, attack=None)
        assert first == second

    def test_distance_changes_the_outcome(self, adapter):
        near = adapter.exchange(distance_km=10.0, pulses=3_000_000, attack=None)
        far = adapter.exchange(distance_km=100.0, pulses=3_000_000, attack=None)
        assert near.key_rate > far.key_rate

    def test_an_unknown_attack_is_refused(self, adapter):
        with pytest.raises(AdapterUnavailableError, match="unknown attack"):
            adapter.exchange(distance_km=50.0, pulses=3_000_000, attack="mind_reading")

    def test_an_impossible_distance_is_refused(self, adapter):
        with pytest.raises(ValueError, match="distance"):
            adapter.exchange(distance_km=-5.0, pulses=3_000_000, attack=None)


class TestFedAvgStrategy:
    @pytest.fixture
    def recorded(self, tmp_path):
        payload = {
            "runs": {
                "honest": {
                    "rounds": [
                        {"accepted": 3, "rejected": 0, "global_metric": 0.71},
                        {"accepted": 3, "rejected": 0, "global_metric": 0.78},
                    ]
                },
                "attacked": {
                    "rounds": [
                        {
                            "accepted": 2,
                            "rejected": 1,
                            "global_metric": 0.66,
                            "rejection_reasons": ["hospital-B: aborted session"],
                        }
                    ]
                },
            }
        }
        (tmp_path / FedAvgStrategy.RESULTS_NAME).write_text(
            json.dumps(payload), encoding="utf-8"
        )
        return tmp_path

    def test_it_satisfies_the_protocol(self, tmp_path):
        assert isinstance(FedAvgStrategy(tmp_path), StrategyProtocol)

    def test_it_serves_the_recorded_round(self, recorded):
        result = FedAvgStrategy(recorded).aggregate(round_id="1", eve=False)
        assert result.accepted_clients == 3
        assert result.global_metric == pytest.approx(0.78)

    def test_the_result_says_it_is_recorded(self, recorded):
        result = FedAvgStrategy(recorded).aggregate(round_id="0", eve=False)
        assert result.source == f"recorded:{FedAvgStrategy.RESULTS_NAME}"

    def test_the_attacked_condition_shows_a_rejection(self, recorded):
        result = FedAvgStrategy(recorded).aggregate(round_id="0", eve=True)
        assert result.rejected_clients == 1
        assert result.accepted_clients == 2
        assert any("hospital-B" in reason for reason in result.rejected_reasons)

    def test_an_out_of_range_round_clamps_to_the_last(self, recorded):
        result = FedAvgStrategy(recorded).aggregate(round_id="99", eve=False)
        assert result.global_metric == pytest.approx(0.78)

    def test_a_non_numeric_round_falls_back_to_the_last(self, recorded):
        result = FedAvgStrategy(recorded).aggregate(round_id="latest", eve=False)
        assert result.global_metric == pytest.approx(0.78)

    def test_a_missing_recording_is_refused_with_instructions(self, tmp_path):
        with pytest.raises(AdapterUnavailableError, match=r"m4_federated\.py"):
            FedAvgStrategy(tmp_path).aggregate(round_id="0", eve=False)

    def test_a_recording_without_the_condition_is_refused(self, tmp_path):
        (tmp_path / FedAvgStrategy.RESULTS_NAME).write_text(
            json.dumps({"runs": {"honest": {"rounds": [{"accepted": 1, "rejected": 0}]}}}),
            encoding="utf-8",
        )
        with pytest.raises(AdapterUnavailableError, match="no 'attacked' condition"):
            FedAvgStrategy(tmp_path).aggregate(round_id="0", eve=True)

    def test_an_empty_recording_is_refused(self, tmp_path):
        (tmp_path / FedAvgStrategy.RESULTS_NAME).write_text(
            json.dumps({"runs": {"honest": {"rounds": []}}}), encoding="utf-8"
        )
        with pytest.raises(AdapterUnavailableError, match="no rounds"):
            FedAvgStrategy(tmp_path).aggregate(round_id="0", eve=False)


class TestTheSeedDependsOnlyOnTheRequest:
    """`/api/security/qkd/session` promises that identical requests replay
    identically. It did not, across restarts.

    The seed mixed in `hash(str(attack))`, and Python salts string hashing per
    process unless PYTHONHASHSEED is set. Re-opening a recorded run after the
    API restarted therefore showed fresh noise rather than the same figures,
    and `test_a_distant_link_fails_below_the_qber_threshold` failed about one
    run in five: at 200 km the GLLP rate sits just below zero, so a different
    draw occasionally produced a positive rate and no abort.
    """

    def test_the_seed_is_pinned(self) -> None:
        """Pinned constants, so a per-process salt cannot creep back in.

        With `hash()` these values differ between interpreter processes, which
        makes this test fail almost every run rather than one in five.
        """
        from app.adapters.qkd import SimulatedQKD

        adapter = SimulatedQKD()
        assert adapter._seed_for(200.0, None) == 20289056
        assert adapter._seed_for(50.0, "pns") == 20273513
        assert adapter._seed_for(50.0, "beam_splitter") == 20272745

    def test_different_attacks_get_different_seeds(self) -> None:
        from app.adapters.qkd import SimulatedQKD

        adapter = SimulatedQKD()
        seeds = {
            adapter._seed_for(50.0, attack)
            for attack in (None, "intercept_resend", "pns", "beam_splitter")
        }
        assert len(seeds) == 4

    def test_distance_changes_the_seed(self) -> None:
        from app.adapters.qkd import SimulatedQKD

        adapter = SimulatedQKD()
        assert adapter._seed_for(50.0, "pns") != adapter._seed_for(51.0, "pns")
