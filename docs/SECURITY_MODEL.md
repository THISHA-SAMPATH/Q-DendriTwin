# Security Model

Status: **Milestone 4 — implemented and measured.** The decoy-state BB84
simulation, the GLLP key rate, four eavesdropper models and the AES-256-GCM
envelope are all implemented, covered by 131 tests, and exercised by
`experiments/m4_keyrate.py` and `experiments/m4_eve_detection.py`. §3 below is no
longer a prediction: the blueprint's detection claim has been tested over 1,400
simulated sessions and the result is recorded in §3.3.

---

## 1. The most important statement in this document

**This project provides no real cryptographic security, and the quantum key
distribution in it is a software simulation.**

- There is no quantum channel. There are no photons. There is no hardware.
- The "quantum" keys are produced by the operating system's CSPRNG
  (`secrets.token_bytes`) and stretched with HKDF-SHA256. What the simulation
  contributes is the **decision of whether a key may be derived at all**, and its
  **length** — not one bit of its entropy. `modules/qkd/crypto.py` states this in
  its own docstring, at the point where a reader is most likely to assume
  otherwise.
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
| Decoy-state estimation of single-photon yield `Y1` and phase error `e1` | Implemented as real mathematics over simulated data. Verified tight: with exact statistics `Y1` recovers the channel transmittance to within the bound's known O(ν) conservatism, and the gap shrinks linearly as ν → 0. |
| GLLP secure key rate | Implemented as real mathematics over simulated data |
| Intercept-resend attack | Simulated |
| Photon-number-splitting attack | Simulated |
| Beam-splitter attack | Simulated. Included because it is the case where *no* abort rule should fire: it is indistinguishable from loss, and the GLLP bound prices it rather than alarming on it. |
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

### 3.3 The corrections, measured

`experiments/m4_eve_detection.py` runs 200 seeded sessions per condition at
50 km with 4,000,000 pulses each — 1,400 sessions in total — and counts aborts
under each criterion separately.

| Attack | Mean QBER | Aborts under QBER > 11% | Aborts under R ≤ 0 |
|---|---|---|---|
| none (honest) | 0.0150 | 0% | 0% |
| intercept-resend, 100% | 0.2575 | **100%** | **100%** |
| intercept-resend, 25% | 0.2006 | **100%** | **100%** |
| intercept-resend, 10% | 0.1413 | **100%** | **100%** |
| photon-number-splitting, full | 0.0150 | **0%** | **100%** |
| photon-number-splitting, 80% | 0.0151 | **0%** | **100%** |
| beam-splitter, 50% tap | 0.0153 | 0% | 0% |

The blueprint's benchmark — "100% session abort rate when simulated
intercept-resend or Photon-Number-Splitting attacks elevate QBER above 11%" —
**holds for intercept-resend and fails completely for photon-number splitting.**
PNS leaves the mean QBER at 0.0150, identical to the honest channel to four
decimal places. A QBER-only rule aborts none of those sessions. The decoy-state
key-rate criterion aborts all of them.

There is a second case the QBER rule gets wrong, with no attacker at all. From
`experiments/m4_keyrate.py`, this channel stops producing secret key between 175
and 190 km, where QBER is still about 6.9% — well under 11%. A QBER-only rule
would keep serving keys from a link that cannot produce any.

So the 11% threshold is wrong in both directions: it misses a real attack, and it
passes a dead channel. It is still computed and displayed, because for
intercept-resend it is the correct and fastest signal.

Under finite sampling the PNS collapse shows up in either of two ways — `Y1`
driven to zero, or its error bound `e1` reaching 1/2 — depending on how many
decoy clicks happen to arrive. Both mark the estimate vacuous and both abort;
`tests/test_qkd_adapter.py` asserts the collapse rather than which bound hit its
limit first.

---

## 4. Known gaps in the QKD model

- **No finite-key analysis.** The sessions sample finite counts, so the estimator
  sees realistic statistical fluctuation, but the *bounds themselves* are
  asymptotic: there is no failure-probability parameter and no concentration
  inequality. Statements about abort behaviour are therefore empirical
  frequencies over simulated runs, not statistical guarantees. This is the
  largest remaining gap in the module.
- **The `q` factor is 1/2 throughout**, stated in `modules/qkd/keyrate.py` as
  `SIFTING_FACTOR` and asserted by a test that the rate never exceeds half the
  signal gain. The blueprint does not define it, which leaves its key-rate curves
  ambiguous by a factor of two.
- **Eve is modelled statistically, not physically.** No quantum state is
  represented anywhere in the module, which is why no state-vector simulator is
  needed and why `qiskit` is not a dependency despite appearing in the
  blueprint's software list. The attacks are models of what Bob's counters would
  show, not simulations of quantum operations.
- **The PNS attacker is idealised.** She is given a lossless forwarding channel
  and perfect quantum memory. This makes the attack stronger than any real
  adversary, which is the right direction for a security argument but means the
  feasibility figures are optimistic for her.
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

## 5a. What the AES-256-GCM layer does and does not provide

Implemented in `modules/qkd/crypto.py` and used by the federated orchestrator.

**What is real:**

- AES-256-GCM from `cryptography` 51.0.1. No primitive is implemented here.
- A fresh random 96-bit nonce per message, never a counter. Nonce reuse under one
  key is catastrophic in GCM — it leaks the authentication subkey — and random
  nonces avoid any shared counter state between participants.
- The round number and client id are passed as GCM associated data, so an
  envelope captured in one round **cannot be replayed into another**. Tested.
- HKDF-SHA256 domain separation, so two keys derived from one session for
  different purposes are independent. Tested.
- A hard refusal: `session_key()` raises `InsecureSessionError` when the session
  aborted, and no caller can override it. This is the one security property of
  the pipeline that is genuinely enforced rather than simulated, and it is what
  the federated gate rests on.

**What is not:**

- The key material is CSPRNG output, not quantum-derived. See §1.
- There is no authentication of *who* a participant is. A client id is a label,
  not an identity; nothing stops a simulated hospital from claiming another's.
- There is no forward secrecy, key rotation policy, or revocation.
- Flower is not used, so there is no network transport to secure. The
  "transmission" is an in-process function call with an encrypt/decrypt pair
  around it (ADR-0019).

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
