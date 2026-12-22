"""The dendritic neuron model.

The invariants here matter more than the accuracy figures: they are what stop a
silent numerical regression from turning the model into a constant predictor
that still looks like it trains.
"""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.dnm import (
    DendriticNeuron,
    DNMConfig,
    binary_cross_entropy,
    binary_cross_entropy_from_logits,
    logsumexp,
    sigmoid,
    softplus,
)


def _and_task(n: int = 400, n_features: int = 6, seed: int = 0):
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 1.0, size=(n, n_features))
    y = ((x[:, 0] > 0.6) & (x[:, 1] < 0.4)).astype(np.float64)
    return x, y


# -- numerical primitives ----------------------------------------------------


def test_sigmoid_does_not_overflow_at_extremes() -> None:
    x = np.array([-1e4, -50.0, 0.0, 50.0, 1e4])
    out = sigmoid(x)
    assert np.all(np.isfinite(out))
    assert out[0] == pytest.approx(0.0)
    assert out[2] == pytest.approx(0.5)
    assert out[-1] == pytest.approx(1.0)


def test_softplus_matches_the_naive_form_where_that_is_safe() -> None:
    x = np.linspace(-20.0, 20.0, 101)
    assert np.allclose(softplus(x), np.log1p(np.exp(x)), atol=1e-10)


def test_softplus_stays_finite_where_the_naive_form_overflows() -> None:
    x = np.array([800.0, 5000.0])
    out = softplus(x)
    assert np.all(np.isfinite(out))
    assert out[0] == pytest.approx(800.0)


def test_log_sigmoid_identity_holds() -> None:
    """log(sigmoid(a)) == -softplus(-a). The whole log-space path rests on this."""
    a = np.linspace(-30.0, 30.0, 121)
    assert np.allclose(-softplus(-a), np.log(sigmoid(a)), atol=1e-9)


def test_logsumexp_survives_values_that_underflow_in_linear_space() -> None:
    x = np.array([[-1000.0, -1001.0, -1002.0]])
    result = logsumexp(x, axis=1)
    assert np.isfinite(result).all()
    assert result[0] == pytest.approx(-1000.0 + np.log(1 + np.exp(-1) + np.exp(-2)))


# -- structure ----------------------------------------------------------------


def test_parameter_count_is_two_per_synapse_plus_the_threshold() -> None:
    model = DendriticNeuron(DNMConfig(n_features=18, n_branches=8))
    assert model.n_parameters == 2 * 8 * 18 + 1


def test_every_synapse_starts_as_a_usable_literal() -> None:
    """Thresholds must start inside [0, 1].

    A threshold outside the feature range makes the synapse a dead constant,
    and one dead-zero synapse kills its whole branch before training starts.
    """
    model = DendriticNeuron(DNMConfig(n_features=18, n_branches=8))
    thresholds = model.q / model.w
    assert np.all(thresholds > 0.0)
    assert np.all(thresholds < 1.0)


def test_output_is_a_probability() -> None:
    x, _ = _and_task()
    model = DendriticNeuron(DNMConfig(n_features=6))
    proba = model.predict_proba(x)
    assert proba.shape == (x.shape[0],)
    assert np.all(proba >= 0.0)
    assert np.all(proba <= 1.0)


# -- gradients ----------------------------------------------------------------


@pytest.mark.parametrize("soma", ["linear", "log"])
def test_analytic_gradients_match_finite_differences(soma: str) -> None:
    """The backward pass is hand-derived, so it is checked against numerics.

    An error here would not crash anything; it would just train to a worse
    model, which is exactly the kind of bug that survives for months.

    The reference is the **logits** form of BCE. The probability form clips, and
    with the log soma the output saturates to exactly 0.0 or 1.0 on some
    samples, which flattens the reference surface and makes a correct gradient
    look 12% wrong — step-size independently, which is what gave it away.
    """
    rng = np.random.default_rng(7)
    x = rng.uniform(0.0, 1.0, size=(32, 5))
    y = (rng.random(32) > 0.5).astype(np.float64)

    model = DendriticNeuron(
        DNMConfig(n_features=5, n_branches=3, soma=soma, l1_synapse=0.0, seed=7)  # type: ignore[arg-type]
    )
    cache = model.forward(x)
    grad_w, grad_q, _ = model.gradients(cache, y)

    def loss_at(matrix: np.ndarray, j: int, i: int, value: float) -> float:
        original = matrix[j, i]
        matrix[j, i] = value
        result = binary_cross_entropy_from_logits(model.forward(x).soma_pre, y)
        matrix[j, i] = original
        return result

    step = 1e-5
    for j in range(3):
        for i in range(5):
            for matrix, analytic in ((model.w, grad_w), (model.q, grad_q)):
                centre = matrix[j, i]
                numeric = (
                    loss_at(matrix, j, i, centre + step) - loss_at(matrix, j, i, centre - step)
                ) / (2 * step)
                assert numeric == pytest.approx(analytic[j, i], abs=1e-9, rel=1e-5)


# -- training -----------------------------------------------------------------


def test_training_reduces_loss() -> None:
    x, y = _and_task()
    model = DendriticNeuron(DNMConfig(n_features=6, n_branches=6, epochs=300))
    history = model.fit(x, y)
    assert history[-1]["loss"] < history[0]["loss"]


def test_model_learns_a_conjunction() -> None:
    """The function class the architecture is supposed to represent natively."""
    x, y = _and_task(n=600)
    x_test, y_test = _and_task(n=400, seed=99)
    model = DendriticNeuron(DNMConfig(n_features=6, n_branches=8, epochs=600))
    model.fit(x, y)
    accuracy = float((model.predict(x_test) == y_test).mean())
    base_rate = float(max(y_test.mean(), 1.0 - y_test.mean()))
    assert accuracy > base_rate + 0.05


def test_training_is_reproducible_for_a_seed() -> None:
    x, y = _and_task()
    first = DendriticNeuron(DNMConfig(n_features=6, epochs=50, seed=11)).fit(x, y)
    second = DendriticNeuron(DNMConfig(n_features=6, epochs=50, seed=11)).fit(x, y)
    assert first[-1]["loss"] == pytest.approx(second[-1]["loss"])


def test_forward_pass_never_produces_nan_at_extreme_fan_in() -> None:
    """At fan-in 500 the branch product underflows to zero even in float64.

    The log-space path must still return finite probabilities; returning NaN
    would propagate into every downstream metric.
    """
    rng = np.random.default_rng(3)
    x = rng.uniform(0.0, 1.0, size=(16, 500))
    model = DendriticNeuron(DNMConfig(n_features=500, n_branches=4))
    cache = model.forward(x)
    assert np.all(np.isfinite(cache.output))
    assert np.all(np.isfinite(cache.log_z))
    assert cache.log_z.min() < -100.0, "expected the product to have collapsed"


def test_linear_soma_gradient_vanishes_where_log_soma_does_not() -> None:
    """ADR-0007's mechanism, as an assertion rather than a claim.

    This is the measurement behind the architecture decision: at high fan-in the
    linear soma's weight gradients collapse while the log soma's do not.
    """
    rng = np.random.default_rng(5)
    x = rng.uniform(0.0, 1.0, size=(64, 120))
    y = (rng.random(64) > 0.5).astype(np.float64)

    linear = DendriticNeuron(
        DNMConfig(n_features=120, n_branches=8, soma="linear", l1_synapse=0.0, seed=5)
    )
    logarithmic = DendriticNeuron(
        DNMConfig(n_features=120, n_branches=8, soma="log", l1_synapse=0.0, seed=5)
    )

    linear_scale = linear.gradient_scale(x, y)["grad_abs_max"]
    log_scale = logarithmic.gradient_scale(x, y)["grad_abs_max"]

    assert linear_scale < 1e-12
    assert log_scale > 1e-3
    assert log_scale / max(linear_scale, 1e-300) > 1e6


def test_binary_cross_entropy_is_finite_at_saturation() -> None:
    assert np.isfinite(binary_cross_entropy(np.array([0.0, 1.0]), np.array([1.0, 0.0])))


def test_logits_loss_matches_the_probability_form_away_from_saturation() -> None:
    pre = np.linspace(-8.0, 8.0, 33)
    target = (np.arange(33) % 2).astype(np.float64)
    assert binary_cross_entropy_from_logits(pre, target) == pytest.approx(
        binary_cross_entropy(sigmoid(pre), target), rel=1e-9
    )


def test_logits_loss_stays_exact_where_the_probability_form_clips() -> None:
    """At z = -200 the probability underflows to 0 and the clipped form reports
    log(1e-12) = 27.6 for a positive label; the exact answer is 200."""
    pre = np.array([-200.0])
    target = np.array([1.0])
    assert binary_cross_entropy_from_logits(pre, target) == pytest.approx(200.0)
    assert binary_cross_entropy(sigmoid(pre), target) < 30.0
