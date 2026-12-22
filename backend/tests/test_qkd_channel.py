"""Channel model: does the physics come out right?

These check the model against facts that hold independently of the
implementation -- loss is exponential in distance, yields are monotone in photon
number, QBER tends to 1/2 when dark counts dominate -- rather than against
numbers the implementation happened to produce.
"""

from __future__ import annotations

import math

import pytest

from modules.qkd.channel import (
    E_DARK,
    ChannelConfig,
    error_rate_n,
    gain,
    multiphoton_fraction,
    photon_number_distribution,
    quantum_bit_error_rate,
    yield_n,
)


class TestChannelConfig:
    def test_transmittance_is_the_detector_efficiency_at_zero_distance(self):
        config = ChannelConfig(distance_km=0.0, detector_efficiency=0.1)
        assert config.transmittance == pytest.approx(0.1)

    def test_loss_is_ten_decibels_every_fifty_kilometres(self):
        # 0.2 dB/km * 50 km = 10 dB = a factor of ten.
        near = ChannelConfig(distance_km=0.0).transmittance
        far = ChannelConfig(distance_km=50.0).transmittance
        assert far == pytest.approx(near / 10.0)

    def test_transmittance_decays_exponentially(self):
        first = ChannelConfig(distance_km=25.0).transmittance
        second = ChannelConfig(distance_km=50.0).transmittance
        third = ChannelConfig(distance_km=75.0).transmittance
        assert second / first == pytest.approx(third / second)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("distance_km", -1.0),
            ("detector_efficiency", 0.0),
            ("detector_efficiency", 1.5),
            ("dark_count_rate", -1e-9),
            ("misalignment", 0.9),
            ("error_correction_efficiency", 0.5),
        ],
    )
    def test_impossible_parameters_are_refused(self, field, value):
        with pytest.raises(ValueError, match=field.split("_")[0]):
            ChannelConfig(**{field: value})


class TestYields:
    def test_zero_photons_yield_only_dark_counts(self):
        config = ChannelConfig(dark_count_rate=1e-6)
        assert yield_n(0, config) == pytest.approx(1e-6)

    def test_one_photon_yield_is_about_the_transmittance(self):
        config = ChannelConfig(distance_km=50.0)
        assert yield_n(1, config) == pytest.approx(config.transmittance, rel=1e-3)

    def test_yield_increases_with_photon_number(self):
        config = ChannelConfig(distance_km=50.0)
        yields = [yield_n(n, config) for n in range(6)]
        assert yields == sorted(yields)

    def test_yield_approaches_one_for_many_photons(self):
        config = ChannelConfig(distance_km=0.0, detector_efficiency=0.5)
        assert yield_n(200, config) == pytest.approx(1.0, abs=1e-6)

    def test_a_negative_photon_number_is_refused(self):
        with pytest.raises(ValueError, match="photon"):
            yield_n(-1, ChannelConfig())


class TestErrorRates:
    def test_vacuum_pulses_err_half_the_time(self):
        # A dark count carries no information, so it is wrong 50% of the time.
        assert error_rate_n(0, ChannelConfig()) == pytest.approx(E_DARK)

    def test_detected_photons_err_at_the_misalignment_rate(self):
        config = ChannelConfig(distance_km=0.0, misalignment=0.02, dark_count_rate=1e-12)
        assert error_rate_n(1, config) == pytest.approx(0.02, rel=1e-3)


class TestGainAndQber:
    def test_gain_is_the_dark_rate_at_zero_intensity(self):
        config = ChannelConfig(dark_count_rate=2e-6)
        assert gain(0.0, config) == pytest.approx(2e-6)

    def test_gain_grows_with_intensity(self):
        config = ChannelConfig(distance_km=50.0)
        gains = [gain(mu, config) for mu in (0.1, 0.3, 0.5, 1.0)]
        assert gains == sorted(gains)

    def test_gain_is_approximately_eta_mu_when_both_are_small(self):
        config = ChannelConfig(distance_km=50.0, dark_count_rate=1e-12)
        expected = config.transmittance * 0.1
        assert gain(0.1, config) == pytest.approx(expected, rel=1e-2)

    def test_qber_sits_near_the_misalignment_on_a_good_link(self):
        config = ChannelConfig(distance_km=0.0, misalignment=0.015)
        assert quantum_bit_error_rate(0.5, config) == pytest.approx(0.015, abs=2e-3)

    def test_qber_rises_with_distance_as_dark_counts_take_over(self):
        rates = [
            quantum_bit_error_rate(0.5, ChannelConfig(distance_km=d))
            for d in (0, 50, 100, 150, 200)
        ]
        assert rates == sorted(rates)

    def test_qber_tends_to_one_half_when_dark_counts_dominate(self):
        # A link so long that essentially every click is a dark count.
        config = ChannelConfig(distance_km=400.0, dark_count_rate=1e-5)
        assert quantum_bit_error_rate(0.5, config) == pytest.approx(E_DARK, abs=0.02)

    def test_a_negative_intensity_is_refused(self):
        with pytest.raises(ValueError, match="intensity"):
            gain(-0.1, ChannelConfig())


class TestPhotonNumberStatistics:
    def test_the_distribution_sums_to_one(self):
        probabilities = photon_number_distribution(0.5, max_n=60)
        assert sum(probabilities) == pytest.approx(1.0, abs=1e-9)

    def test_it_matches_the_poisson_formula(self):
        probabilities = photon_number_distribution(0.5, max_n=5)
        for n, probability in enumerate(probabilities):
            expected = math.exp(-0.5) * 0.5**n / math.factorial(n)
            assert probability == pytest.approx(expected)

    def test_multiphoton_fraction_grows_with_intensity(self):
        fractions = [multiphoton_fraction(mu) for mu in (0.1, 0.3, 0.5, 1.0)]
        assert fractions == sorted(fractions)

    def test_multiphoton_fraction_is_the_conditional_probability(self):
        # P(n >= 2 | n >= 1), which is what matters: Bob only sees pulses that
        # contained at least one photon.
        mu = 0.5
        numerator = 1.0 - math.exp(-mu) - mu * math.exp(-mu)
        denominator = 1.0 - math.exp(-mu)
        assert multiphoton_fraction(mu) == pytest.approx(numerator / denominator)
