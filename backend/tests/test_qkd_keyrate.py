"""Decoy-state estimation and the GLLP key rate."""

from __future__ import annotations

import math

import pytest

from modules.qkd.channel import ChannelConfig, gain, quantum_bit_error_rate
from modules.qkd.keyrate import (
    SIFTING_FACTOR,
    analytic_rate,
    binary_entropy,
    estimate_decoy,
    optimal_signal_intensity,
    secure_key_rate,
)


class TestBinaryEntropy:
    def test_certainty_carries_no_entropy(self):
        assert binary_entropy(0.0) == 0.0
        assert binary_entropy(1.0) == 0.0

    def test_a_fair_coin_carries_one_bit(self):
        assert binary_entropy(0.5) == pytest.approx(1.0)

    def test_it_is_symmetric_about_one_half(self):
        for p in (0.01, 0.11, 0.25, 0.4):
            assert binary_entropy(p) == pytest.approx(binary_entropy(1.0 - p))

    def test_it_increases_towards_one_half(self):
        values = [binary_entropy(p) for p in (0.01, 0.05, 0.11, 0.25, 0.5)]
        assert values == sorted(values)

    def test_the_eleven_percent_figure_is_where_entropy_reaches_a_half(self):
        # This is where the blueprint's threshold comes from: at QBER = 11% the
        # error-correction leak alone consumes about half the sifted key, which
        # with f = 1.16 is roughly the most a one-way protocol can give back.
        assert binary_entropy(0.11) == pytest.approx(0.5, abs=0.001)

    def test_out_of_range_probabilities_are_treated_as_certainty(self):
        assert binary_entropy(-0.1) == 0.0
        assert binary_entropy(1.4) == 0.0


class TestDecoyEstimation:
    @staticmethod
    def _estimate(config: ChannelConfig, mu: float = 0.5, nu: float = 0.1):  # noqa: ANN205
        return estimate_decoy(
            gain_signal=gain(mu, config),
            gain_decoy=gain(nu, config),
            gain_vacuum=gain(0.0, config),
            qber_signal=quantum_bit_error_rate(mu, config),
            qber_decoy=quantum_bit_error_rate(nu, config),
            mu=mu,
            nu=nu,
        )

    def test_the_single_photon_yield_approaches_the_transmittance(self):
        # The true single-photon yield is eta. The two-decoy bound with a vacuum
        # decoy is conservative by O(nu), so at nu = 0.1 it sits a few percent
        # low. That is the estimator being honest, not an error.
        config = ChannelConfig(distance_km=50.0)
        estimate = self._estimate(config)
        assert estimate.y1_lower == pytest.approx(config.transmittance, rel=0.05)
        assert estimate.y1_lower < config.transmittance

    def test_the_bound_tightens_linearly_as_the_decoy_intensity_shrinks(self):
        # The sharpest available check on the algebra: the gap between the bound
        # and the true yield must vanish as nu -> 0, and do so linearly. A sign
        # error or a mis-stated denominator would break the proportionality even
        # where it happened to leave the magnitude plausible.
        config = ChannelConfig(distance_km=50.0)
        eta = config.transmittance
        ratios = []
        for nu in (0.1, 0.05, 0.02, 0.01):
            estimate = self._estimate(config, nu=nu)
            gap = (eta - estimate.y1_lower) / eta
            assert gap > 0.0
            ratios.append(gap / nu)
        # gap / nu is constant to within a few percent across a tenfold range.
        assert max(ratios) / min(ratios) < 1.2
        # And the gap itself shrinks monotonically.
        assert ratios[0] * 0.1 > ratios[-1] * 0.01

    def test_the_single_photon_error_recovers_the_misalignment(self):
        config = ChannelConfig(distance_km=50.0, misalignment=0.015)
        assert self._estimate(config).e1_upper == pytest.approx(0.015, abs=0.005)

    def test_it_is_a_lower_bound_not_an_estimate(self):
        config = ChannelConfig(distance_km=50.0)
        assert self._estimate(config).y1_lower <= config.transmittance * 1.001

    def test_the_bound_holds_across_distances(self):
        for distance in (0.0, 25.0, 50.0, 100.0):
            config = ChannelConfig(distance_km=distance)
            estimate = self._estimate(config)
            assert estimate.y1_lower == pytest.approx(config.transmittance, rel=0.06)
            assert estimate.y1_lower <= config.transmittance

    def test_q1_is_the_single_photon_probability_times_the_yield(self):
        config = ChannelConfig(distance_km=50.0)
        estimate = self._estimate(config)
        expected = 0.5 * math.exp(-0.5) * estimate.y1_lower
        assert estimate.q1_lower == pytest.approx(expected)

    def test_the_single_photon_fraction_is_below_one(self):
        estimate = self._estimate(ChannelConfig(distance_km=50.0))
        assert 0.0 < estimate.single_photon_fraction < 1.0

    def test_a_suppressed_decoy_gain_collapses_the_bound(self):
        # This is the photon-number-splitting signature: the decoy gain comes in
        # far below what the signal gain implies.
        config = ChannelConfig(distance_km=50.0)
        estimate = estimate_decoy(
            gain_signal=gain(0.5, config),
            gain_decoy=gain(0.1, config) / 10.0,
            gain_vacuum=gain(0.0, config),
            qber_signal=0.015,
            qber_decoy=0.015,
            mu=0.5,
            nu=0.1,
        )
        assert estimate.vacuous
        assert estimate.y1_lower == 0.0

    def test_a_vacuous_bound_is_reported_not_raised(self):
        # A collapsed bound is a physical result, not a programming error.
        config = ChannelConfig(distance_km=50.0)
        estimate = estimate_decoy(
            gain_signal=gain(0.5, config),
            gain_decoy=0.0,
            gain_vacuum=gain(0.0, config),
            qber_signal=0.015,
            qber_decoy=0.0,
            mu=0.5,
            nu=0.1,
        )
        assert estimate.vacuous
        assert estimate.e1_upper == 0.5

    @pytest.mark.parametrize(("mu", "nu"), [(0.5, 0.5), (0.1, 0.5), (0.5, 0.0), (0.5, -0.1)])
    def test_degenerate_intensities_are_refused(self, mu, nu):
        config = ChannelConfig()
        with pytest.raises(ValueError, match="nu"):
            estimate_decoy(
                gain_signal=gain(mu, config),
                gain_decoy=gain(max(nu, 1e-9), config),
                gain_vacuum=gain(0.0, config),
                qber_signal=0.015,
                qber_decoy=0.015,
                mu=mu,
                nu=nu,
            )


class TestSecureKeyRate:
    def test_an_honest_short_link_yields_a_key(self):
        _, rate = analytic_rate(ChannelConfig(distance_km=10.0))
        assert rate > 0.0

    def test_the_rate_falls_with_distance(self):
        rates = [analytic_rate(ChannelConfig(distance_km=d))[1] for d in (0, 25, 50, 75, 100)]
        assert rates == sorted(rates, reverse=True)

    def test_the_rate_tracks_the_transmittance_over_the_linear_regime(self):
        # Doubling the loss should roughly halve the rate while dark counts are
        # still negligible: the single-photon term dominates and is linear in eta.
        _, near = analytic_rate(ChannelConfig(distance_km=25.0))
        _, far = analytic_rate(ChannelConfig(distance_km=75.0))
        ratio = near / far
        transmittance_ratio = (
            ChannelConfig(distance_km=25.0).transmittance
            / ChannelConfig(distance_km=75.0).transmittance
        )
        assert ratio == pytest.approx(transmittance_ratio, rel=0.1)

    def test_a_long_enough_link_cannot_produce_a_key(self):
        _, rate = analytic_rate(ChannelConfig(distance_km=250.0))
        assert rate <= 0.0

    def test_a_negative_rate_is_returned_not_clamped(self):
        # The magnitude says how far from viable the link is, which a clamp
        # to zero would throw away.
        _, rate = analytic_rate(ChannelConfig(distance_km=300.0))
        assert rate < 0.0

    def test_a_vacuous_estimate_gives_a_non_positive_rate(self):
        config = ChannelConfig(distance_km=50.0)
        estimate = estimate_decoy(
            gain_signal=gain(0.5, config),
            gain_decoy=gain(0.1, config) / 10.0,
            gain_vacuum=gain(0.0, config),
            qber_signal=0.015,
            qber_decoy=0.015,
            mu=0.5,
            nu=0.1,
        )
        rate = secure_key_rate(estimate, error_correction_efficiency=1.16)
        assert rate <= 0.0

    def test_better_error_correction_gives_a_higher_rate(self):
        ideal = ChannelConfig(distance_km=50.0, error_correction_efficiency=1.0)
        real = ChannelConfig(distance_km=50.0, error_correction_efficiency=1.3)
        assert analytic_rate(ideal)[1] > analytic_rate(real)[1]

    def test_the_rate_never_exceeds_half_the_signal_gain(self):
        # Sifting discards half the detections, so no accounting can beat that.
        for distance in (0.0, 50.0, 100.0):
            estimate, rate = analytic_rate(ChannelConfig(distance_km=distance))
            assert rate <= SIFTING_FACTOR * estimate.gain_signal

    def test_an_insecure_link_can_fail_below_the_eleven_percent_threshold(self):
        # ADR-0006. The blueprint's QBER rule would keep this link open even
        # though no secret key can be extracted from it.
        config = ChannelConfig(distance_km=200.0)
        estimate, rate = analytic_rate(config)
        assert rate <= 0.0
        assert estimate.qber_signal < 0.11


class TestIntensityOptimisation:
    def test_the_optimum_is_a_moderate_intensity(self):
        # Literature puts the decoy-state optimum near mu = 0.5; well away from
        # both zero (no signal) and one (too many multi-photon pulses).
        mu, _ = optimal_signal_intensity(ChannelConfig(distance_km=50.0))
        assert 0.3 <= mu <= 0.9

    def test_the_optimum_beats_its_neighbours(self):
        config = ChannelConfig(distance_km=50.0)
        mu, rate = optimal_signal_intensity(config)
        assert rate >= analytic_rate(config, mu=mu * 0.5)[1]
        assert rate >= analytic_rate(config, mu=min(mu * 1.5, 0.99))[1]

    def test_the_optimum_shifts_down_as_distance_grows(self):
        # Longer links are hurt more by multi-photon pulses, so the best
        # intensity falls.
        near, _ = optimal_signal_intensity(ChannelConfig(distance_km=0.0))
        far, _ = optimal_signal_intensity(ChannelConfig(distance_km=150.0))
        assert far <= near
