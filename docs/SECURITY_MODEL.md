# Security Model

Status: **Milestone 0.** Application security controls are designed, not
implemented. The AES-256-GCM primitive has been smoke-tested in the installed
environment; nothing else exists yet.

---

## 1. The most important statement in this document

**This project provides no real cryptographic security, and the quantum key
distribution in it is a software simulation.**

- There is no quantum channel. There are no photons. There is no hardware.
- The "quantum" keys are produced by a classical pseudo-random generator inside a
  simulation of the BB84 protocol.
- Nothing here protects any real communication, and nothing here should be used
  to protect one.

The purpose of Module 2 is to model and visualise the decoy-state BB84 protocol
and its attack detection behaviour as a research exercise. Any statement that
this project delivers quantum-secured communication would be false.

---

## 2. What is actually modelled, and what the model gets right

| Element | Status |
|---|---|
| Weak coherent pulse source with signal / decoy / vacuum intensities | Simulated |
| Fibre attenuation, detector dark counts, efficiency mismatch | Simulated |
| Decoy-state estimation of single-photon yield `Y1` and phase error `e1` | Implemented as real mathematics over simulated data |
| GLLP secure key rate | Implemented as real mathematics over simulated data |
| Intercept-resend attack | Simulated |
| Photon-number-splitting attack | Simulated |
| AES-256-GCM authenticated encryption | **Real.** Uses `cryptography`'s AESGCM, not a hand-rolled cipher. |

The mathematics is genuine. The physics is simulated. That distinction is the
whole of this document.

---

## 3. Two corrections to the originating blueprint

### 3.1 PNS attacks do not raise QBER

`docs/Q-DendriTwin_Blueprint.pdf` states that photon-number-splitting attacks are
detected when they "elevate QBER above 11%". This is incorrect. A PNS attacker
keeps one photon from a multi-photon pulse and forwards the rest untouched,
gaining information **without introducing errors**. The blueprint's abort rule
would never fire on the attack it claims to detect.

This project therefore implements **two independent detectors**:

| Attack | Detector |
|---|---|
| Intercept-resend | QBER monitor. A full random-basis IR attack drives QBER toward 25%. |
| Photon-number-splitting | Decoy-state yield and gain consistency check on `Y1` and `e1`. |

They are reported separately in the UI and in results.

### 3.2 The abort criterion is key-rate based, not a fixed QBER threshold

11% is the Shor-Preskill bound for single-photon BB84 under one-way
post-processing. It is not a valid abort threshold for decoy-state weak-coherent-
pulse BB84, where the secure key rate reaches zero at a lower QBER once the
error-correction inefficiency factor (`f(E) ≈ 1.16`), detector efficiency and
dark counts are accounted for. Hard-coding 11% would let sessions "pass" while
producing no secure key.

**This project aborts when the estimated secure key rate is non-positive.**

Both corrections are recorded as ADR-0006.

---

## 4. Known gaps in the QKD model

- **No finite-key analysis.** Results are asymptotic. Statements about abort
  behaviour are therefore not statistical guarantees.
- **The `q` factor must be stated explicitly** wherever a key rate is reported
  (1/2 for symmetric basis choice, approaching 1 for efficient BB84). The
  blueprint does not define it, which leaves its key-rate curves ambiguous by a
  factor of two.
- No modelling of detector blinding, Trojan-horse, or time-shift attacks.
- No device-independent or measurement-device-independent variants.

---

## 5. What "post-quantum" does and does not mean here

AES-256-GCM already offers roughly 128-bit security against Grover's algorithm,
so symmetric encryption is not the weak point in a real post-quantum threat
model. The genuine gap in deployed systems is **key exchange**, and the practical
answer there today is a standardised key-encapsulation mechanism such as ML-KEM
(FIPS 203) — not QKD, which requires dedicated optical infrastructure.

This project models QKD because it is the research subject, not because it is the
right engineering answer to harvest-now-decrypt-later. Saying so plainly is more
credible than implying otherwise. A future comparison arm against ML-KEM would
strengthen the work and is noted as an opportunity, not a commitment.

---

## 6. Application security (Milestones 2 onward)

Ordinary software security, independent of the QKD narrative:

- **No hardcoded secrets.** Configuration via `pydantic-settings` and `.env`,
  with `.env.example` committed and `.env` git-ignored. The application currently
  requires no secrets at all.
- **No secrets in frontend code or in any response body.**
- **Input validation at the boundary.** Every request body is a Pydantic model.
  Uploads are checked for declared type, magic bytes, and a maximum size before
  anything touches them.
- **Uploaded files are untrusted.** They are stored under a generated id, never
  under a client-supplied filename, and never executed or passed to a shell.
- **No custom cryptography.** AES-256-GCM comes from `cryptography`. Nothing is
  hand-rolled.
- **Centralised error handling** that does not leak stack traces or filesystem
  paths to clients.
- **Structured logging** that never logs key material, raw uploads, or secrets.
- **CORS restricted** to the local development origin.
- The application binds to localhost and is not intended for network exposure.

---

## 7. Out of scope

Authentication, authorisation, multi-tenancy, audit logging, rate limiting, and
transport security are **not implemented and not planned**. This is a local,
single-user research demonstration. It is not deployed, not exposed, and not
hardened for deployment. Treating it as production software would be a mistake.
