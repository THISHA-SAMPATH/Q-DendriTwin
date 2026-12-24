# Presenting Q-DendriTwin

Companion to the slide deck *Four premises, four failures*. This file is the
part that is not on the slides: timing, the questions an examiner will actually
ask, and the answers that are defensible.

Every number quoted here is in `experiments/results/`. Nothing in this file may
be said on stage unless it is traceable to a file in that folder or to
`docs/EXPERIMENTS.md`.

---

## The one-sentence version

> I built a four-module platform from a blueprint, then tested the four claims
> it rests on against parameter-matched controls. All four failed. I then took
> the strongest thread — that the benchmark is contaminated and the model does
> not transfer — to an external dataset, and that failed too. **Every one of
> those results is a replication**, which I established independently and
> located in the literature only afterwards. There is no unclaimed finding in
> this project, and I am going to tell you exactly why.

If the talk gets cut to two minutes, say that and stop.

---

## Timing — 20 minutes, 14 slides

| Slides | Minutes | What it has to achieve |
|---|---|---|
| Cover, Built | 2 | The results come from working code, not a failed build. Move fast. |
| Method | 3 | **Earn the rest.** Pre-registration, matched controls, paired statistics. |
| Dendritic, Kernel, Concentration | 5 | Two failures plus the mechanism for one of them. |
| QBER, Segmentation | 3 | The physics error and the missed target. |
| Scoreboard | 2 | Pause. Let it sit. |
| Power, Literature, Deep model | 4 | Three self-corrections, delivered without defensiveness. |
| Verdict, Next | 1 | Say the headline, then the open items. Stop. |

At 15 minutes: drop Built and Segmentation.
At 10 minutes: Method → Scoreboard → Literature → Verdict. Four slides.

---

## The question bank

Ordered by how likely they are and how much damage a weak answer does.

**Two of these decide the session: 1 ("what is new?") and 13 ("why these four
modules?"). Rehearse those two until they are flat and unhesitating.** Both
have answers that sound like concessions. Deliver them as findings.

### 1. "So what is actually new here?"

The one that decides the session. Do not reach for something.

> The provenance type system is engineering worth describing — five labels
> enforced by the type system, a contract test that walks every response model,
> and one renderer, so a number cannot reach the screen without saying what kind
> of thing it is. On the science: three refinements. The five-model leakage
> spread against a single published figure. Separating composition from
> generalisation in the transfer failure — the literature reports that transfer
> fails, and I showed the target set is *easier* on the factor that predicts
> failure and the model is still worse within matched strata, which rules out
> "the first dataset was simply easy". And the shape of that failure: it is
> silence rather than degradation, 11.3% empty masks against 3.1%. None is a
> discovery. I am not going to inflate them into one.

Then stop. Do not fill the silence.

### 2. "If everything failed, why should we take this seriously?"

> Because four claims got four answers, and I can show you how each was
> measured. A project that confirms its own blueprint on every axis has usually
> not tested it. The failures are the evidence that the tests were real.

### 3. "Isn't your quantum kernel just badly tuned?"

Strongest technical challenge. Answer in three parts:

1. The controls share folds, hyperparameter budget and preprocessing. The
   quantum arm gets the same treatment, not less.
2. The failure has a measured mechanism, not just a bad number: off-diagonal
   Gram mass falls 0.3512 → 0.0915 → 0.0217 → 0.0068 at 2/4/6/8 qubits.
   Tuning the SVM does not change a kernel matrix approaching the identity.
3. This is a known effect with a theory paper (Thanasilp et al.,
   *Nature Communications*). I measured an instance of it.

If pressed on the PCA: yes, compressing fingerprints to 6 components retains
only 35.6% of variance and costs roughly 0.04 AUC. **It costs both arms that.**
The quantum deficit is on top of it.

### 4. "Six qubits is classically simulable. What did you prove about quantum computing?"

> Nothing, and I should say that before you do. This compares two similarity
> functions on a classical machine. It says the specific feature map in the
> blueprint does not help on this dataset. It says nothing about quantum
> hardware, and I have not claimed otherwise anywhere in the project.

### 5. "Your BB84 is simulated. Why does the result mean anything?"

> It means the blueprint's *detection criterion* is wrong, which is a statement
> about the criterion, not about physics. Under photon-number splitting the
> simulated QBER is 0.015036 — identical to the honest channel to six figures —
> so a QBER threshold has nothing to fire on. The decoy-state criterion catches
> it in 200 of 200 sessions. That is exactly why decoy states exist, and the
> finding is that the blueprint specified a rule its own threat model defeats.

Never let "simulated BB84" and "quantum-secure" sit in the same sentence.

### 6. "Eight seeds, then thirty-two. Did you stop when you liked the answer?"

> No, and the direction of the change is the evidence. Going to 32 seeds made
> the result *less* flattering in one respect: the quantum arm won 6 of 480
> comparisons, where the 8-seed run showed a clean 0 of 120. I reported the
> worse number. The seed count was chosen from the exact Wilcoxon floor —
> 2/2⁸ = 0.0078, which 15 Holm-corrected comparisons cannot survive — not from
> looking at results.

### 7. "You ran R3 to find something and it found nothing. Isn't that a wasted experiment?"

> It is a resolved question, which is not the same as a wasted one. I stated
> three predictions before it ran and all three held, including R3.4, which
> said the CNN would come in *below* 1-NN and therefore cap the contribution.
> A prediction that constrains your own claim and then holds is worth more than
> the headline number.

### 8. "Why did you not check the literature first?"

Do not defend this.

> That is the biggest process error in the project. I treated the blueprint as
> a specification instead of as a hypothesis with a prior-art question attached.
> One afternoon of searching at the start would have reframed two of these
> experiments as replications from the beginning — which is what they are.
> It is recorded as ADR-0037.

### 9. "Five claims are unreconciled. Why?"

> Because the register was not filled in for five milestones while I was busy
> building. They are marked unreconciled rather than quietly dropped, and a
> test now fails if a registered claim has no verdict. I would rather show you
> five admitted gaps than a register that looks complete because I deleted the
> inconvenient rows.

### 10. "Is this clinically useful?"

> No, and nothing in the project claims it is. The segmentation is below its
> own pre-registered target, the data is a public research dataset with known
> duplicate problems, there is no clinical validation of any kind, and the
> molecular screener has no therapeutic relationship to breast ultrasound at
> all. The platform now refuses to put a compound in a scan's report and says
> why on screen.

### 11. "What would you do with another six months?"

Not a fifth module. Claims already made that are not yet supported:

- Finite-key analysis for Module 2 — the current key rates are asymptotic.
- ~~A one-command reproduction script (claim 5.2).~~ Built: `reprodiff`, which
  also checks that figures quoted in the documents come from the result files
  (ADR-0051).
- Per-rule support and fidelity in the dendritic checkpoint (ADR-0026).
- ~~Publisher verification of the BUSI licence.~~ Done: CC BY 4.0 (ADR-0052).
- **Excluding BUSI's published defects** — 70 axilla frames, 155 duplicates, 19
  questionable labels (ADR-0052). This replaces the licence as the most
  consequential open item and is the honest answer to "what would you fix
  first?".

### 12. "Did you write this yourself?"

Answer plainly and do not be defensive. State what you directed, what you
decided, and what you verified. The register, the decision records and the
self-corrections are the artefacts that show judgement, and they are the ones
worth pointing at. If the project used AI assistance, say so in one sentence —
an examiner who discovers it after an evasion will discount everything else.

### 13. "Why are these four things in one system?"

**The most dangerous question in the bank, and the most likely opening one.**
There is no scientific answer, and inventing one loses the room. The honest
answer is a finding about the project, so give it as one.

> They are not in one system, and that is a result rather than an excuse. The
> blueprint specifies a pipeline: ultrasound, then dendritic AI, then federated
> learning over a quantum-secured channel, then molecular screening, then a
> twin. I implemented all four and then tested the connections. **One of the
> four links exists.** The segmentation mask really does become the twin's
> geometry. The other three do not: the federated layer reads no scan, and the
> screener targets BACE-1, which is Alzheimer's — the scans are breast
> ultrasound, so there is no therapeutic relationship to have. The platform
> states that on every session report rather than letting four panels side by
> side imply the diagram.
>
> If I started again I would build the first module and the validation
> apparatus, and nothing else.

Do not say "that was the brief". It is true and it sounds like blame. The
project's own documentation says the blueprint should have been treated as a
hypothesis with a prior-art question attached (ADR-0037); the same judgement
applies to its architecture, and saying so unprompted is worth more than the
four modules are.

### 14. "You replicated known results. What was the point?"

> Corroboration, and it was not free. I measured BUSI's duplication
> independently, on a different hash and protocol, and landed on the same eight
> cross-class lesion groups that the dataset card lists — which I had not read.
> That is evidence the count is right, and it is not a contribution. The
> contribution, such as it is, is narrower: ruling out the explanation that
> would have let the transfer failure off, and characterising the failure as
> silence rather than degradation. Both are refinements of a known result and
> the register labels them that way.

The trap is accepting "so it was pointless". Replication has value; it is just
not the value of discovery, and the difference is the thing to be precise
about.

---

## Things never to say

| Do not say | Because |
|---|---|
| "quantum-secured" without "simulated" | The project's own README forbids it. |
| "our method outperforms" | It does not. Four times over. |
| "clinically validated" / "diagnostic accuracy" | There is no clinical validation. |
| "we discovered" | Three experiments say otherwise, and ADR-0049 says it again for the external-validation work. |
| "externally validated" without the result | It was, and it failed: 0.578 against 0.718. The phrase implies the opposite. |
| "novel" about the duplication or the transfer finding | Both are in the literature. ADR-0049. |
| "the data shows 40% duplicates" | Measured here: 174 of 780, **22.3%**. The 40% figure is another group's, on a different threshold. |
| "statistically significant" about the 8-seed run | It was not. That is slide 10. |

---

## Have open during Q&A

- `experiments/results/` — every number on every slide.
- `docs/EXPERIMENTS.md` — the 27-claim reconciliation table.
- `docs/DECISIONS.md` — ADR-0035 (the race the end-to-end tests caught),
  ADR-0036 (the unreconciled claims), ADR-0037 (the literature check).
- The running app, if there is a projector — showing the twin refusing to
  connect a compound to a scan is a 15-second demonstration of the whole
  provenance argument.

---

## The disposition to hold

The strongest thing in this project is not a result. It is that the method was
turned on its own conclusions three times — a power analysis that overturned my
own reporting, a literature check that demoted both headline findings, and an
experiment run specifically to overturn the conclusion that nothing was left,
which failed to.

An examiner who sees a student decline to oversell their own work learns more
about their judgement than any positive result would show. Do not spend that by
reaching for a finding at the end.
