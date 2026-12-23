# reprodiff

Check that a project's reported results still come from its code.

Artifact evaluation asks whether a repository runs. It does not ask whether
what it produces is what the paper says it produced, and those are different
questions. A figure is typed into prose once and then outlives several
revisions of the experiment behind it — which is how a paper comes to quote a
number its own repository no longer contains, with every test passing and the
code running fine.

`reprodiff` asks both halves:

```
reprodiff verify     re-run each experiment, diff the fresh result against
                     the committed one, field by field
reprodiff cite       check that figures quoted in documents resolve to a
                     path in a committed result file
reprodiff check      both
```

No dependencies. Python 3.11 or later, standard library only.

## Use

Declare what the project claims in `reprodiff.toml` at its root:

```toml
[reprodiff]
tolerance = 1e-9
ignore = ["wall_clock_s", "created_at"]

[[experiment]]
name = "external_validation"
command = ["python", "experiments/r5_external_validation.py"]
produces = "experiments/results/r5_external_validation.json"
tags = ["fast"]
estimated_minutes = 0.5

[[citation]]
document = "README.md"
source = "experiments/results/r5_external_validation.json"
path = "overall.dice_mean"
display = "{:.3f}"
```

That citation says: the README must contain `0.578`, and that text must be
`overall.dice_mean` from that result file, rendered to three decimals. If
either side moves, the check fails and says which.

Then:

```
python -m reprodiff check --tag fast
```

Exit codes are the contract: **0** everything agreed, **1** something
disagreed, **2** the tool could not do its job. The distinction between 1 and
2 matters in CI — 1 is a finding about the project, 2 is a broken check.

### Paths

`path` is dotted, with `[n]` for list positions and negative indices counting
from the end, so a confidence interval's upper bound is `overall.dice_ci[-1]`
without hardcoding its length.

### Exclusions

`ignore` drops a key wherever it appears, at any depth. `ignore_paths` drops
by dotted path and takes wildcards. **Prefer `ignore_paths`**: excluding
`timing.seconds` cannot accidentally mask a result field that happens to share
the name, which `ignore = ["seconds"]` would.

## What it does for you

- **Clears each output before running**, so an experiment that silently stops
  writing a file is caught rather than passing against the stale committed
  copy sitting next to it. This is the failure most likely to be reported as a
  success, and it is the reason the tool deletes before it runs.
- **Restores everything in a `finally`.** Verification necessarily overwrites
  the committed results — the experiment writes where it always writes. A
  crash, a non-zero exit, or a keyboard interrupt must not leave the
  repository holding regenerated numbers that disagree with its own prose.
  Files that did not exist are removed again, so a first run does not leave
  behind an output that looks like a committed baseline.
- **Treats booleans as booleans.** `True == 1` in Python, so a verdict field
  flipping to a count would otherwise pass without a word.
- **Reports every difference**, with its full path, not just the first.

## Non-goals

Read these before claiming anything about a project that passes.

1. **This is not tamper-evidence.** It detects drift and mistakes, not a
   determined author — the committed results are ordinary files anyone can
   edit. [Nonrepudiable experimental
   results](https://arxiv.org/pdf/2605.08586) argues for cryptographic
   attestations binding results to the computation that produced them. This
   tool is the weak, cheap version of that idea and is not a substitute for it.
2. **It does not verify the environment.** Same numbers from a different
   library version, a different dataset, or a different seed still pass. Pin
   those elsewhere; `reprodiff` only asks whether the output moved.
3. **It does not find figures in prose.** A citation is declared, never
   guessed. A guess that silently matches the wrong number — and in a document
   full of figures it would — is worse than no check at all. The cost is that
   an undeclared figure is unchecked, and the tool cannot tell you how many
   those are.
4. **It does not check reasoning.** Every number can be reproducible and
   correctly cited while the conclusion drawn from them is wrong.
5. **JSON only.** CSV, YAML and plain-text results are not read.

## Tests

```
python -m pytest tools/reprodiff/tests
```

101 tests. The ones worth reading first are in `tests/test_runner.py`
under `TestPreserved` — the restore is the safety-critical part of this tool,
not the comparison, because a broken restore corrupts the thing it was
checking.

## Provenance

Extracted from [Q-DendriTwin](../../README.md), where it replaced a
hand-rolled script that did the first half only. The second half — binding
quoted figures to result fields — exists because that project twice published
a claim it had to retract, and a check that only re-runs code would have
caught neither.
