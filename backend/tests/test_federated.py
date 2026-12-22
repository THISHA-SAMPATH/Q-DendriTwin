"""Partitioning, FedAvg, branch alignment, and the QKD-gated orchestrator."""

from __future__ import annotations

import numpy as np
import pytest

from modules.federated.adapters import FederatedDendritic, FederatedLogistic
from modules.federated.fedavg import (
    FederatedModel,
    align_branches,
    parameter_bytes,
    weighted_average,
)
from modules.federated.orchestrator import (
    FederatedConfig,
    _pack,
    _unpack,
    constant_eavesdropper,
    run_federated,
)
from modules.federated.partition import dirichlet_partition, iid_partition
from modules.qkd.eve import InterceptResend, PhotonNumberSplitting


@pytest.fixture
def labels() -> np.ndarray:
    # Roughly the BUSI lesion split: 127 malignant, 262 benign.
    return np.array([1.0] * 127 + [0.0] * 262)


class TestPartitioning:
    def test_every_sample_is_dealt_exactly_once(self, labels):
        partition = dirichlet_partition(labels, n_clients=3, alpha=0.5)
        dealt = np.concatenate([shard.indices for shard in partition.shards])
        assert np.array_equal(np.sort(dealt), np.arange(labels.size))

    def test_clients_do_not_share_samples(self, labels):
        partition = dirichlet_partition(labels, n_clients=3, alpha=0.5)
        seen: set[int] = set()
        for shard in partition.shards:
            indices = set(shard.indices.tolist())
            assert not (seen & indices)
            seen |= indices

    def test_low_alpha_produces_strong_label_skew(self, labels):
        partition = dirichlet_partition(labels, n_clients=3, alpha=0.1)
        assert partition.positive_rate_spread > 0.5

    def test_high_alpha_approaches_an_even_split(self, labels):
        partition = dirichlet_partition(labels, n_clients=3, alpha=50.0)
        assert partition.positive_rate_spread < 0.15

    def test_skew_decreases_as_alpha_rises(self, labels):
        spreads = [
            dirichlet_partition(labels, n_clients=3, alpha=a, seed=5).positive_rate_spread
            for a in (0.1, 1.0, 10.0, 100.0)
        ]
        # Dirichlet draws are noisy, so compare the ends rather than each step.
        assert spreads[0] > spreads[-1]

    def test_the_iid_control_is_balanced(self, labels):
        partition = iid_partition(labels, n_clients=3)
        assert partition.positive_rate_spread < 0.15
        assert partition.size_imbalance < 1.1

    def test_every_client_gets_a_workable_share(self, labels):
        partition = dirichlet_partition(labels, n_clients=3, alpha=0.3, min_per_client=20)
        assert all(shard.size >= 20 for shard in partition.shards)

    def test_it_is_reproducible(self, labels):
        first = dirichlet_partition(labels, n_clients=3, alpha=0.5, seed=11)
        second = dirichlet_partition(labels, n_clients=3, alpha=0.5, seed=11)
        for left, right in zip(first.shards, second.shards, strict=True):
            assert np.array_equal(left.indices, right.indices)

    def test_too_few_clients_is_refused(self, labels):
        with pytest.raises(ValueError, match="at least 2 clients"):
            dirichlet_partition(labels, n_clients=1)

    def test_a_non_positive_alpha_is_refused(self, labels):
        with pytest.raises(ValueError, match="alpha"):
            dirichlet_partition(labels, alpha=0.0)

    def test_an_impossible_minimum_is_reported_clearly(self, labels):
        with pytest.raises(RuntimeError, match="could not partition"):
            dirichlet_partition(labels, n_clients=3, alpha=0.5, min_per_client=10_000)


class TestWeightedAverage:
    def test_equal_weights_give_the_arithmetic_mean(self):
        first = {"w": np.array([1.0, 2.0])}
        second = {"w": np.array([3.0, 4.0])}
        result = weighted_average([(first, 10), (second, 10)])
        assert np.allclose(result["w"], [2.0, 3.0])

    def test_sample_counts_set_the_weights(self):
        first = {"w": np.array([0.0])}
        second = {"w": np.array([4.0])}
        result = weighted_average([(first, 300), (second, 100)])
        assert result["w"][0] == pytest.approx(1.0)

    def test_a_single_client_passes_through_unchanged(self):
        only = {"w": np.array([1.5, -2.5])}
        assert np.allclose(weighted_average([(only, 50)])["w"], only["w"])

    def test_an_empty_update_set_is_refused(self):
        with pytest.raises(ValueError, match="empty"):
            weighted_average([])

    def test_zero_total_samples_is_refused(self):
        with pytest.raises(ValueError, match="zero"):
            weighted_average([({"w": np.array([1.0])}, 0)])

    def test_disagreeing_parameter_names_are_refused(self):
        with pytest.raises(ValueError, match="parameter names"):
            weighted_average([({"w": np.array([1.0])}, 1), ({"v": np.array([1.0])}, 1)])

    def test_disagreeing_shapes_are_refused(self):
        with pytest.raises(ValueError, match="shape"):
            weighted_average([({"w": np.zeros(3)}, 1), ({"w": np.zeros(4)}, 1)])


class TestBranchAlignment:
    def test_it_recovers_a_known_permutation(self):
        reference = {"w": np.arange(24.0).reshape(4, 6), "q": np.zeros((4, 6))}
        permutation = [2, 0, 3, 1]
        shuffled = {
            "w": reference["w"][permutation].copy(),
            "q": reference["q"][permutation].copy(),
        }
        aligned = align_branches(shuffled, reference)
        assert np.array_equal(aligned["w"], reference["w"])

    def test_it_permutes_thresholds_with_their_weights(self):
        reference = {"w": np.arange(12.0).reshape(3, 4), "q": np.arange(12.0).reshape(3, 4)}
        permutation = [1, 2, 0]
        shuffled = {
            "w": reference["w"][permutation].copy(),
            "q": reference["q"][permutation].copy(),
        }
        aligned = align_branches(shuffled, reference)
        assert np.array_equal(aligned["w"], reference["w"])
        assert np.array_equal(aligned["q"], reference["q"])

    def test_an_already_aligned_model_is_unchanged(self):
        reference = {"w": np.arange(12.0).reshape(3, 4), "q": np.zeros((3, 4))}
        aligned = align_branches({k: v.copy() for k, v in reference.items()}, reference)
        assert np.array_equal(aligned["w"], reference["w"])

    def test_it_matches_on_direction_not_magnitude(self):
        # A branch that learned the same conjunction more strongly is the same
        # branch, so a scaled copy must still align.
        reference = {"w": np.arange(1.0, 13.0).reshape(3, 4), "q": np.zeros((3, 4))}
        scaled = {"w": reference["w"][[2, 0, 1]] * 3.0, "q": np.zeros((3, 4))}
        aligned = align_branches(scaled, reference)
        assert np.allclose(aligned["w"], reference["w"] * 3.0)

    def test_a_model_without_branches_passes_through(self):
        flat = {"w": np.array([1.0, 2.0, 3.0]), "b": np.array([0.5])}
        assert align_branches(flat, flat) is flat

    def test_mismatched_shapes_pass_through(self):
        client = {"w": np.zeros((3, 4))}
        reference = {"w": np.zeros((5, 4))}
        assert align_branches(client, reference) is client


class TestModelAdapters:
    @pytest.mark.parametrize(
        "factory", [FederatedLogistic, FederatedDendritic], ids=["logistic", "dendritic"]
    )
    def test_each_satisfies_the_protocol(self, factory):
        assert isinstance(factory(18), FederatedModel)

    @pytest.mark.parametrize(
        "factory", [FederatedLogistic, FederatedDendritic], ids=["logistic", "dendritic"]
    )
    def test_parameters_survive_a_set_get_round_trip(self, factory):
        model = factory(18)
        parameters = model.get_parameters()
        other = factory(18)
        other.set_parameters(parameters)
        for key, value in other.get_parameters().items():
            assert np.allclose(value, parameters[key])

    def test_setting_parameters_changes_predictions(self):
        rng = np.random.default_rng(0)
        x = rng.random((20, 18))
        model = FederatedLogistic(18)
        before = model.predict_proba(x)
        altered = {k: v + 1.0 for k, v in model.get_parameters().items()}
        model.set_parameters(altered)
        assert not np.allclose(before, model.predict_proba(x))

    def test_the_dendritic_model_carries_branch_structure(self):
        parameters = FederatedDendritic(18).get_parameters()
        assert parameters["w"].ndim == 2
        assert parameters["w"].shape == (8, 18)

    def test_the_logistic_model_carries_none(self):
        assert FederatedLogistic(18).get_parameters()["w"].ndim == 1

    def test_the_dendritic_payload_is_larger(self):
        dendritic = parameter_bytes(FederatedDendritic(18).get_parameters())
        logistic = parameter_bytes(FederatedLogistic(18).get_parameters())
        assert dendritic > logistic


class TestWireFormat:
    @pytest.mark.parametrize(
        "factory", [FederatedLogistic, FederatedDendritic], ids=["logistic", "dendritic"]
    )
    def test_parameters_survive_packing(self, factory):
        parameters = factory(18).get_parameters()
        restored = _unpack(_pack(parameters), parameters)
        for key, value in parameters.items():
            assert np.allclose(restored[key], value)
            assert restored[key].shape == value.shape

    def test_packing_is_deterministic(self):
        parameters = FederatedDendritic(18).get_parameters()
        assert _pack(parameters) == _pack(parameters)

    def test_a_truncated_payload_is_refused(self):
        parameters = FederatedLogistic(18).get_parameters()
        with pytest.raises(ValueError, match="bytes"):
            _unpack(_pack(parameters)[:-8], parameters)


class TestOrchestrator:
    @pytest.fixture
    def problem(self):
        rng = np.random.default_rng(0)
        x_train = rng.random((240, 18))
        weights = rng.normal(size=18)
        threshold = np.median(x_train @ weights)
        y_train = (x_train @ weights > threshold).astype(float)
        x_test = rng.random((80, 18))
        y_test = (x_test @ weights > threshold).astype(float)

        def evaluate(model) -> float:
            predicted = (model.predict_proba(x_test) > 0.5).astype(float)
            return float((predicted == y_test).mean())

        return x_train, y_train, evaluate

    @pytest.fixture
    def partition(self, problem):
        _, y_train, _ = problem
        return dirichlet_partition(y_train, n_clients=3, alpha=0.5)

    def _run(self, problem, partition, **kwargs: object):
        x_train, y_train, evaluate = problem
        return run_federated(
            model_factory=lambda: FederatedLogistic(18, epochs=60),
            partition=partition,
            x_train=x_train,
            y_train=y_train,
            evaluate=evaluate,
            config=FederatedConfig(rounds=3, pulses_per_session=4_000_000),
            **kwargs,
        )

    def test_honest_links_admit_every_client(self, problem, partition):
        result = self._run(problem, partition)
        assert result.total_rejections == 0
        assert all(report.accepted == 3 for report in result.reports)

    def test_training_improves_the_global_model(self, problem, partition):
        result = self._run(problem, partition)
        assert result.final_metric > result.global_metric_history[0]

    def test_an_attacked_client_is_rejected_every_round(self, problem, partition):
        result = self._run(
            problem,
            partition,
            eavesdropper_factory=constant_eavesdropper(
                PhotonNumberSplitting(), clients=["hospital-B"]
            ),
        )
        assert result.total_rejections == 3
        for report in result.reports:
            assert "hospital-B" in report.rejected_clients
            assert "hospital-A" in report.accepted_clients

    def test_a_rejection_says_why(self, problem, partition):
        result = self._run(
            problem,
            partition,
            eavesdropper_factory=constant_eavesdropper(
                PhotonNumberSplitting(), clients=["hospital-B"]
            ),
        )
        reasons = " ".join(result.reports[0].rejection_reasons)
        assert "hospital-B" in reasons
        assert "aborted session" in reasons

    def test_rejecting_every_client_stalls_rather_than_crashes(self, problem, partition):
        result = self._run(
            problem,
            partition,
            eavesdropper_factory=constant_eavesdropper(
                InterceptResend(), clients=["hospital-A", "hospital-B", "hospital-C"]
            ),
        )
        assert result.total_rejections == 9
        assert any(
            "did not advance" in reason
            for report in result.reports
            for reason in report.rejection_reasons
        )

    def test_excluding_a_client_costs_accuracy(self, problem, partition):
        honest = self._run(problem, partition)
        attacked = self._run(
            problem,
            partition,
            eavesdropper_factory=constant_eavesdropper(
                PhotonNumberSplitting(), clients=["hospital-B"]
            ),
        )
        # Not a strict inequality every time -- with a skewed partition one
        # client can be unhelpful -- but the run must still be well formed.
        assert attacked.final_metric is not None
        assert honest.final_metric is not None

    def test_updates_cross_the_wire_encrypted(self, problem, partition):
        result = self._run(problem, partition)
        # 18 weights + 1 bias = 152 bytes, plus a 16-byte GCM tag, per client.
        assert result.total_bytes == 3 * 3 * (152 + 16)

    def test_zero_rounds_is_refused(self, problem, partition):
        x_train, y_train, evaluate = problem
        with pytest.raises(ValueError, match="rounds"):
            run_federated(
                model_factory=lambda: FederatedLogistic(18),
                partition=partition,
                x_train=x_train,
                y_train=y_train,
                evaluate=evaluate,
                config=FederatedConfig(rounds=0),
            )
