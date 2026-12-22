"""AES-256-GCM envelopes keyed from a QKD session.

Uses `cryptography`'s AESGCM and HKDF-SHA256. **No cryptographic primitive is
implemented here** -- CLAUDE.md §9 forbids it and it would be the single most
likely place to introduce a real vulnerability. This module is composition and
policy only.

## What "quantum-derived key" means here, exactly

It means: *a key whose length and whose authorisation to exist were decided by
a simulated protocol run.* The key bytes come from `secrets.token_bytes`, which
is the operating system's CSPRNG.

There is no quantum channel in this repository, so there is no quantum entropy
to extract. A real deployment would feed the sifted, error-corrected,
privacy-amplified bits in as HKDF input keying material; the function signature
accommodates that -- `input_keying_material` is a parameter -- but what this
code supplies is classical randomness.

**Therefore nothing here provides post-quantum security.** AES-256 is believed
to retain roughly 128-bit security against Grover's algorithm, which is a
property of AES and has nothing to do with the BB84 simulation attached to it.
The simulation's contribution is an authorisation decision, not entropy.

## What the session gate does provide

A refusal to produce a key when the simulated protocol says the channel is not
secure. That is a real, testable behaviour of the pipeline, and it is the part
worth having: an aborted session cannot be made to yield a key by any caller.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from modules.qkd.bb84 import SessionResult

#: AES-256.
KEY_BYTES = 32
#: 96 bits is the GCM-native nonce length; any other length forces an extra
#: GHASH step and loses the security proof's tightness.
NONCE_BYTES = 12
#: Below this, a session has not produced enough material to key anything, even
#: though the protocol technically succeeded.
MIN_SECURE_KEY_BITS = 256


class InsecureSessionError(RuntimeError):
    """Raised when a key is requested from a session that aborted."""


@dataclass(frozen=True, slots=True)
class Envelope:
    """One AES-256-GCM ciphertext and everything needed to open it.

    The nonce is stored because it must never be reused with the same key, and
    `associated_data` is stored because GCM authenticates but does not encrypt
    it -- it is the round number and sender, which a recipient must be able to
    check before trusting the payload.
    """

    nonce: bytes
    ciphertext: bytes
    associated_data: bytes

    def __post_init__(self) -> None:
        if len(self.nonce) != NONCE_BYTES:
            msg = f"nonce must be {NONCE_BYTES} bytes, got {len(self.nonce)}"
            raise ValueError(msg)


def session_key(
    result: SessionResult,
    *,
    context: bytes,
    input_keying_material: bytes | None = None,
) -> bytes:
    """Derive a 256-bit key for a session, or refuse.

    `context` is bound into HKDF's `info` so that two keys derived from the same
    session for different purposes are independent. Pass the round number and
    the participants.

    `input_keying_material` is where a real implementation would supply the
    privacy-amplified bits. When omitted, fresh CSPRNG bytes are used and the
    result is **not** quantum-derived in any sense -- see the module docstring.
    """
    if not result.secure:
        reasons = ", ".join(reason.value for reason in result.abort_reasons)
        msg = (
            f"refusing to derive a key from an aborted session ({reasons}). "
            f"The session measured QBER {result.qber_signal:.4f} and key rate "
            f"{result.key_rate_per_pulse:.3e} per pulse."
        )
        raise InsecureSessionError(msg)

    if result.secure_key_bits < MIN_SECURE_KEY_BITS:
        msg = (
            f"session produced {result.secure_key_bits} secure bits, below the "
            f"{MIN_SECURE_KEY_BITS} needed for a 256-bit key with margin. Send "
            f"more pulses or shorten the link."
        )
        raise InsecureSessionError(msg)

    material = input_keying_material or secrets.token_bytes(KEY_BYTES)
    return HKDF(
        algorithm=hashes.SHA256(),
        length=KEY_BYTES,
        salt=None,
        info=b"q-dendritwin/v1/" + context,
    ).derive(material)


def encrypt(key: bytes, plaintext: bytes, *, associated_data: bytes) -> Envelope:
    """Encrypt with a fresh random nonce.

    The nonce is drawn per call and never derived from a counter. A GCM nonce
    reused under one key is catastrophic -- it leaks the authentication subkey
    and so forges arbitrary messages -- and a random 96-bit nonce avoids any
    shared counter state between participants.
    """
    if len(key) != KEY_BYTES:
        msg = f"key must be {KEY_BYTES} bytes for AES-256, got {len(key)}"
        raise ValueError(msg)
    nonce = secrets.token_bytes(NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, associated_data)
    return Envelope(nonce=nonce, ciphertext=ciphertext, associated_data=associated_data)


def decrypt(key: bytes, envelope: Envelope) -> bytes:
    """Open an envelope, or raise `InvalidTag`.

    The tag failure is deliberately not caught: a caller that cannot tell a
    forged update from a genuine one has no reason to be running this at all.
    """
    if len(key) != KEY_BYTES:
        msg = f"key must be {KEY_BYTES} bytes for AES-256, got {len(key)}"
        raise ValueError(msg)
    return AESGCM(key).decrypt(envelope.nonce, envelope.ciphertext, envelope.associated_data)


def verify_round_trip(key: bytes, payload: bytes, *, associated_data: bytes) -> bool:
    """Encrypt then decrypt and confirm the payload survives.

    Used as a start-up self-check. It proves the composition is wired correctly;
    it proves nothing about the cipher, which is not ours to prove.
    """
    try:
        return decrypt(key, encrypt(key, payload, associated_data=associated_data)) == payload
    except InvalidTag:
        return False
