"""Session orchestration, the abort decision, and the AES-256-GCM envelope."""

from __future__ import annotations

import pytest
from cryptography.exceptions import InvalidTag

from modules.qkd.bb84 import AbortReason, run_session
from modules.qkd.channel import ChannelConfig
from modules.qkd.crypto import (
    KEY_BYTES,
    MIN_SECURE_KEY_BITS,
    NONCE_BYTES,
    Envelope,
    InsecureSessionError,
    decrypt,
    encrypt,
    session_key,
    verify_round_trip,
)
from modules.qkd.eve import (
    BeamSplitter,
    InterceptResend,
    NoEavesdropper,
    PhotonNumberSplitting,
)
from modules.qkd.keyrate import BLUEPRINT_QBER_THRESHOLD

PULSES = 4_000_000


@pytest.fixture
def config() -> ChannelConfig:
    return ChannelConfig(distance_km=50.0)


@pytest.fixture
def honest(config):
    return run_session(config, eavesdropper=NoEavesdropper(), pulses=PULSES)


class TestSessionMechanics:
    def test_an_honest_session_succeeds(self, honest):
        assert honest.secure
        assert honest.abort_reasons == (AbortReason.NONE,)
        assert honest.secure_key_bits > 0

    def test_it_is_reproducible_for_a_given_seed(self, config):
        first = run_session(config, pulses=PULSES, seed=7)
        second = run_session(config, pulses=PULSES, seed=7)
        assert first.counts == second.counts
        assert first.key_rate_per_pulse == second.key_rate_per_pulse

    def test_different_seeds_give_different_counts(self, config):
        first = run_session(config, pulses=PULSES, seed=1)
        second = run_session(config, pulses=PULSES, seed=2)
        assert first.counts != second.counts

    def test_the_pulse_budget_is_fully_allocated(self, honest):
        counts = honest.counts
        total = counts["signal_pulses"] + counts["decoy_pulses"] + counts["vacuum_pulses"]
        assert total == honest.pulses_sent

    def test_vacuum_pulses_measure_the_dark_rate(self, config):
        # Needs a large budget to mean anything: at 4M pulses only ~0.6 vacuum
        # clicks are expected, which measures nothing. At 1e9 the expectation is
        # ~150 and the Poisson spread is about 8%.
        result = run_session(config, pulses=1_000_000_000)
        counts = result.counts
        observed = counts["vacuum_clicks"] / counts["vacuum_pulses"]
        assert observed == pytest.approx(config.dark_count_rate, rel=0.3)

    def test_errors_never_exceed_clicks(self, honest):
        counts = honest.counts
        assert counts["signal_errors"] <= counts["signal_clicks"]
        assert counts["decoy_errors"] <= counts["decoy_clicks"]

    def test_sampled_gain_tracks_the_analytic_gain(self, honest, config):
        from modules.qkd.channel import gain

        counts = honest.counts
        observed = counts["signal_clicks"] / counts["signal_pulses"]
        assert observed == pytest.approx(gain(0.5, config), rel=0.1)

    def test_too_few_pulses_aborts_for_want_of_data(self, config):
        result = run_session(config, pulses=1000)
        assert not result.secure
        assert AbortReason.INSUFFICIENT_DETECTIONS in result.abort_reasons

    @pytest.mark.parametrize(
        ("signal_share", "decoy_share"),
        [(0.0, 0.2), (1.0, 0.2), (0.9, 0.2), (0.5, 0.0)],
    )
    def test_impossible_pulse_shares_are_refused(self, config, signal_share, decoy_share):
        with pytest.raises(ValueError, match="share"):
            run_session(
                config, pulses=PULSES, signal_share=signal_share, decoy_share=decoy_share
            )


class TestAbortDecision:
    def test_intercept_resend_aborts_on_both_criteria(self, config):
        result = run_session(config, eavesdropper=InterceptResend(), pulses=PULSES)
        assert not result.secure
        assert AbortReason.QBER_THRESHOLD in result.abort_reasons
        assert AbortReason.NON_POSITIVE_KEY_RATE in result.abort_reasons
        assert result.flagged_by_qber_rule

    def test_pns_aborts_on_the_decoy_criterion_alone(self, config):
        result = run_session(config, eavesdropper=PhotonNumberSplitting(), pulses=PULSES)
        assert not result.secure
        assert AbortReason.VACUOUS_DECOY_BOUND in result.abort_reasons
        assert AbortReason.QBER_THRESHOLD not in result.abort_reasons
        assert not result.flagged_by_qber_rule

    def test_pns_is_exactly_the_case_a_qber_rule_would_miss(self, config):
        result = run_session(config, eavesdropper=PhotonNumberSplitting(), pulses=PULSES)
        assert result.missed_by_qber_rule
        assert result.qber_signal < BLUEPRINT_QBER_THRESHOLD

    def test_a_missed_session_says_so_in_its_notes(self, config):
        result = run_session(config, eavesdropper=PhotonNumberSplitting(), pulses=PULSES)
        assert any("would have passed" in note for note in result.notes)

    def test_the_beam_splitter_does_not_trigger_an_abort(self, config):
        result = run_session(config, eavesdropper=BeamSplitter(0.5), pulses=PULSES)
        assert result.secure
        assert not result.missed_by_qber_rule

    def test_an_aborted_session_yields_no_key_bits(self, config):
        for eve in (InterceptResend(), PhotonNumberSplitting()):
            result = run_session(config, eavesdropper=eve, pulses=PULSES)
            assert result.secure_key_bits == 0

    def test_a_long_link_aborts_without_any_eavesdropper(self):
        # At 200 km this channel's QBER is about 9%, below the blueprint's 11%
        # threshold, while the GLLP rate has already gone non-positive. So an
        # honest but dead link is a second case the QBER rule gets wrong -- it
        # would keep serving keys from a channel that cannot produce them.
        # (Past ~220 km QBER does cross 11% and both rules agree again.)
        result = run_session(ChannelConfig(distance_km=200.0), pulses=1_000_000_000)
        assert not result.secure
        assert AbortReason.NON_POSITIVE_KEY_RATE in result.abort_reasons
        assert result.qber_signal < BLUEPRINT_QBER_THRESHOLD
        assert result.missed_by_qber_rule


class TestKeyDerivation:
    def test_an_honest_session_yields_a_256_bit_key(self, honest):
        assert len(session_key(honest, context=b"round=0")) == KEY_BYTES

    def test_the_context_separates_keys(self, honest):
        first = session_key(honest, context=b"round=0;client=A")
        second = session_key(honest, context=b"round=0;client=B")
        assert first != second

    def test_the_same_material_and_context_give_the_same_key(self, honest):
        material = b"x" * 32
        first = session_key(honest, context=b"r", input_keying_material=material)
        second = session_key(honest, context=b"r", input_keying_material=material)
        assert first == second

    @pytest.mark.parametrize(
        "eve", [InterceptResend(), PhotonNumberSplitting()], ids=["intercept", "pns"]
    )
    def test_an_aborted_session_cannot_be_made_to_yield_a_key(self, config, eve):
        result = run_session(config, eavesdropper=eve, pulses=PULSES)
        with pytest.raises(InsecureSessionError, match="aborted session"):
            session_key(result, context=b"round=0")

    def test_the_refusal_names_the_reason(self, config):
        result = run_session(config, eavesdropper=PhotonNumberSplitting(), pulses=PULSES)
        with pytest.raises(InsecureSessionError, match="vacuous_decoy_bound"):
            session_key(result, context=b"round=0")

    def test_a_session_with_too_little_material_is_refused(self, config):
        # Secure, but not enough bits to key anything.
        result = run_session(ChannelConfig(distance_km=180.0), pulses=3_000_000)
        if result.secure and result.secure_key_bits < MIN_SECURE_KEY_BITS:
            with pytest.raises(InsecureSessionError, match="secure bits"):
                session_key(result, context=b"round=0")


class TestEnvelope:
    @pytest.fixture
    def key(self, honest) -> bytes:
        return session_key(honest, context=b"round=0")

    def test_a_payload_survives_a_round_trip(self, key):
        assert verify_round_trip(key, b"model-update", associated_data=b"round=0")

    def test_the_ciphertext_carries_a_sixteen_byte_tag(self, key):
        envelope = encrypt(key, b"abc", associated_data=b"round=0")
        assert len(envelope.ciphertext) == 3 + 16

    def test_each_call_uses_a_fresh_nonce(self, key):
        nonces = {encrypt(key, b"same", associated_data=b"r").nonce for _ in range(32)}
        assert len(nonces) == 32

    def test_identical_plaintexts_give_different_ciphertexts(self, key):
        first = encrypt(key, b"same", associated_data=b"r")
        second = encrypt(key, b"same", associated_data=b"r")
        assert first.ciphertext != second.ciphertext

    def test_a_tampered_ciphertext_is_rejected(self, key):
        envelope = encrypt(key, b"model-update", associated_data=b"round=0")
        flipped = envelope.ciphertext[:-1] + bytes([envelope.ciphertext[-1] ^ 0x01])
        with pytest.raises(InvalidTag):
            decrypt(key, Envelope(envelope.nonce, flipped, envelope.associated_data))

    def test_replaying_into_another_round_is_rejected(self, key):
        # The round number is authenticated, so an envelope cannot be moved.
        envelope = encrypt(key, b"model-update", associated_data=b"round=0")
        with pytest.raises(InvalidTag):
            decrypt(key, Envelope(envelope.nonce, envelope.ciphertext, b"round=1"))

    def test_a_wrong_key_is_rejected(self, honest, key):
        other = session_key(honest, context=b"different")
        envelope = encrypt(key, b"model-update", associated_data=b"round=0")
        with pytest.raises(InvalidTag):
            decrypt(other, envelope)

    def test_a_wrong_nonce_is_rejected(self, key):
        envelope = encrypt(key, b"model-update", associated_data=b"round=0")
        with pytest.raises(InvalidTag):
            decrypt(key, Envelope(bytes(NONCE_BYTES), envelope.ciphertext, b"round=0"))

    @pytest.mark.parametrize("length", [16, 24, 31, 33])
    def test_a_key_of_the_wrong_length_is_refused(self, length):
        with pytest.raises(ValueError, match="AES-256"):
            encrypt(bytes(length), b"x", associated_data=b"r")

    def test_a_nonce_of_the_wrong_length_is_refused(self):
        with pytest.raises(ValueError, match="nonce"):
            Envelope(b"short", b"ciphertext", b"aad")
