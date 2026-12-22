"""Eavesdropper models, and which signal actually catches each one.

The test that matters most here is
`test_pns_is_invisible_to_the_blueprints_qber_rule`: it pins ADR-0006 against
the blueprint's stated benchmark. If that test ever starts failing because PNS
began raising QBER, the model is wrong, not the ADR.
"""

from __future__ import annotations

import pytest

from modules.qkd.channel import ChannelConfig, gain, quantum_bit_error_rate
from modules.qkd.eve import (
    BeamSplitter,
    Eavesdropper,
    InterceptResend,
    NoEavesdropper,
    PhotonNumberSplitting,
    observe_all,
)
from modules.qkd.keyrate import BLUEPRINT_QBER_THRESHOLD, estimate_decoy, secure_key_rate

MU, NU = 0.5, 0.1


def _verdict(eve: object, config: ChannelConfig) -> tuple[float, float]:
    """Return (QBER, key rate) under one eavesdropper."""
    signal, decoy, vacuum = observe_all(eve, config, mu=MU, nu=NU)
    estimate = estimate_decoy(
        gain_signal=signal.gain,
        gain_decoy=decoy.gain,
        gain_vacuum=vacuum.gain,
        qber_signal=signal.qber,
        qber_decoy=decoy.qber,
        mu=MU,
        nu=NU,
    )
    return signal.qber, secure_key_rate(
        estimate, error_correction_efficiency=config.error_correction_efficiency
    )


@pytest.fixture
def config() -> ChannelConfig:
    return ChannelConfig(distance_km=50.0)


class TestProtocolConformance:
    @pytest.mark.parametrize(
        "eve",
        [NoEavesdropper(), InterceptResend(), PhotonNumberSplitting(), BeamSplitter()],
    )
    def test_every_model_satisfies_the_protocol(self, eve):
        assert isinstance(eve, Eavesdropper)

    @pytest.mark.parametrize(
        "eve",
        [NoEavesdropper(), InterceptResend(), PhotonNumberSplitting(), BeamSplitter()],
    )
    def test_every_model_declares_what_detects_it(self, eve):
        assert eve.detected_by
        assert eve.name


class TestNoEavesdropper:
    def test_it_reproduces_the_channel_exactly(self, config):
        observation = NoEavesdropper().observe(MU, config)
        assert observation.gain == pytest.approx(gain(MU, config))
        assert observation.qber == pytest.approx(quantum_bit_error_rate(MU, config))

    def test_an_honest_link_yields_a_key(self, config):
        qber, rate = _verdict(NoEavesdropper(), config)
        assert rate > 0.0
        assert qber < BLUEPRINT_QBER_THRESHOLD


class TestInterceptResend:
    def test_full_interception_drives_qber_towards_one_quarter(self, config):
        qber, _ = _verdict(InterceptResend(1.0), config)
        assert qber == pytest.approx(0.25, abs=0.02)

    def test_qber_rises_with_the_intercepted_fraction(self, config):
        rates = [_verdict(InterceptResend(f), config)[0] for f in (0.0, 0.25, 0.5, 1.0)]
        assert rates == sorted(rates)

    def test_the_blueprints_qber_rule_does_catch_it(self, config):
        # Credit where due: for this attack the blueprint's rule is correct.
        qber, rate = _verdict(InterceptResend(1.0), config)
        assert qber > BLUEPRINT_QBER_THRESHOLD
        assert rate <= 0.0

    def test_it_also_restores_loss_which_is_a_second_tell(self, config):
        honest = NoEavesdropper().observe(MU, config)
        attacked = InterceptResend(1.0).observe(MU, config)
        assert attacked.gain > honest.gain

    def test_partial_interception_is_still_caught(self, config):
        _, rate = _verdict(InterceptResend(0.2), config)
        assert rate <= 0.0

    @pytest.mark.parametrize("fraction", [-0.1, 1.5])
    def test_an_impossible_fraction_is_refused(self, fraction):
        with pytest.raises(ValueError, match="fraction"):
            InterceptResend(fraction)


class TestPhotonNumberSplitting:
    def test_it_leaves_qber_at_the_honest_value(self, config):
        honest, _ = _verdict(NoEavesdropper(), config)
        attacked, _ = _verdict(PhotonNumberSplitting(), config)
        assert attacked == pytest.approx(honest, abs=0.002)

    def test_pns_is_invisible_to_the_blueprints_qber_rule(self, config):
        """ADR-0006, pinned against the blueprint's stated benchmark.

        The blueprint claims a '100% session abort rate when ... PNS attacks
        elevate QBER above 11%'. PNS does not elevate QBER, so a QBER-only rule
        aborts 0% of these sessions. The decoy criterion aborts all of them.
        """
        qber, rate = _verdict(PhotonNumberSplitting(), config)
        assert qber < BLUEPRINT_QBER_THRESHOLD, "PNS must not raise QBER"
        assert rate <= 0.0, "but it must still destroy the key rate"

    def test_it_matches_the_signal_gain_it_calibrated_against(self, config):
        # The whole point of the attack: Bob sees nothing wrong at the signal
        # intensity.
        honest = NoEavesdropper().observe(MU, config)
        attacked = PhotonNumberSplitting().observe(MU, config, signal_intensity=MU)
        assert attacked.gain == pytest.approx(honest.gain, rel=0.01)

    def test_but_the_decoy_gain_gives_it_away(self, config):
        honest = NoEavesdropper().observe(NU, config)
        attacked = PhotonNumberSplitting().observe(NU, config, signal_intensity=MU)
        # Far fewer multi-photon pulses at the decoy intensity, so Eve cannot
        # deliver the gain Bob expects there.
        assert attacked.gain < honest.gain / 2.0

    def test_it_collapses_the_single_photon_bound(self, config):
        signal, decoy, vacuum = observe_all(PhotonNumberSplitting(), config, mu=MU, nu=NU)
        estimate = estimate_decoy(
            gain_signal=signal.gain,
            gain_decoy=decoy.gain,
            gain_vacuum=vacuum.gain,
            qber_signal=signal.qber,
            qber_decoy=decoy.qber,
            mu=MU,
            nu=NU,
        )
        assert estimate.vacuous
        assert estimate.y1_lower == 0.0

    def test_it_is_caught_at_every_distance_where_it_is_feasible(self):
        for distance in (25.0, 50.0, 100.0, 150.0):
            config = ChannelConfig(distance_km=distance)
            attacker = PhotonNumberSplitting()
            if not attacker.feasible(config, MU):
                continue
            qber, rate = _verdict(attacker, config)
            assert rate <= 0.0, f"PNS not caught at {distance} km"
            assert qber < BLUEPRINT_QBER_THRESHOLD, f"PNS raised QBER at {distance} km"

    def test_masking_needs_less_forwarding_as_distance_grows(self, config):
        # A lossier channel is easier to imitate: Bob expects fewer clicks.
        attacker = PhotonNumberSplitting()
        near = attacker.forwarding_probability(ChannelConfig(distance_km=10.0), MU)
        far = attacker.forwarding_probability(ChannelConfig(distance_km=100.0), MU)
        assert far < near

    def test_partial_suppression_is_still_caught(self, config):
        _, rate = _verdict(PhotonNumberSplitting(suppression=0.8), config)
        assert rate <= 0.0

    @pytest.mark.parametrize("suppression", [-0.1, 1.5])
    def test_an_impossible_suppression_is_refused(self, suppression):
        with pytest.raises(ValueError, match="suppression"):
            PhotonNumberSplitting(suppression)


class TestBeamSplitter:
    def test_it_looks_exactly_like_extra_loss(self, config):
        attacked = BeamSplitter(0.5).observe(MU, config)
        equivalent = ChannelConfig(
            distance_km=config.distance_km,
            detector_efficiency=config.detector_efficiency * 0.5,
        )
        assert attacked.gain == pytest.approx(gain(MU, equivalent))

    def test_it_does_not_raise_qber(self, config):
        honest, _ = _verdict(NoEavesdropper(), config)
        attacked, _ = _verdict(BeamSplitter(0.5), config)
        assert attacked == pytest.approx(honest, abs=0.002)

    def test_no_abort_rule_catches_it_and_none_should(self, config):
        # It is indistinguishable from loss, so there is nothing to detect. The
        # GLLP bound simply returns a lower rate, which is the correct response.
        _, honest_rate = _verdict(NoEavesdropper(), config)
        _, attacked_rate = _verdict(BeamSplitter(0.5), config)
        assert attacked_rate > 0.0
        assert attacked_rate < honest_rate

    def test_a_heavier_tap_costs_more_key(self, config):
        rates = [_verdict(BeamSplitter(t), config)[1] for t in (0.0, 0.25, 0.5, 0.75)]
        assert rates == sorted(rates, reverse=True)

    @pytest.mark.parametrize("tap", [-0.1, 1.0, 1.5])
    def test_an_impossible_tap_is_refused(self, tap):
        with pytest.raises(ValueError, match="tap"):
            BeamSplitter(tap)


class TestRelativeDetectability:
    def test_only_the_two_real_attacks_destroy_the_key(self, config):
        verdicts = {
            eve.name: _verdict(eve, config)[1] > 0.0
            for eve in (
                NoEavesdropper(),
                InterceptResend(),
                PhotonNumberSplitting(),
                BeamSplitter(0.5),
            )
        }
        assert verdicts == {
            "none": True,
            "intercept-resend": False,
            "photon-number-splitting": False,
            "beam-splitter": True,
        }

    def test_qber_alone_catches_only_one_of_the_two(self, config):
        """The measured summary of why the abort criterion was changed."""
        caught_by_qber = {
            eve.name: _verdict(eve, config)[0] > BLUEPRINT_QBER_THRESHOLD
            for eve in (InterceptResend(), PhotonNumberSplitting())
        }
        assert caught_by_qber == {
            "intercept-resend": True,
            "photon-number-splitting": False,
        }
