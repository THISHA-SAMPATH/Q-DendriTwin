---
title: 'reprodiff: binding the numbers in a paper to the files they came from'
tags:
  - Python
  - reproducibility
  - research software
  - provenance
  - continuous integration
authors:
  - name: "Thisha Sampath"
    orcid: "TODO: 0000-0000-0000-0000 — register at orcid.org, it is free"
    affiliation: 1
affiliations:
  - name: "TODO: your institution, or 'Independent researcher, <country>'"
    index: 1
date: 24 December 2026
bibliography: paper.bib
---

# Summary

`reprodiff` checks that the numbers a project reports still come from its code.
It performs two checks, which answer two different questions.

`reprodiff verify` re-runs each recorded experiment and compares the fresh
result against the committed one, field by field, at a declared numerical
tolerance. `reprodiff cite` takes every figure quoted in a document, together
with the result file and dotted path it was supposed to come from, and checks
that the figure appears in the document and that the path still renders to it.
A manifest written in TOML declares both: the experiments, and each citation as
a binding between a span of prose and a field in a result file.

The tool has no runtime dependencies and requires only Python 3.11 or later.
Its exit codes are part of its contract: `0` means everything agreed, `1` means
something disagreed, and `2` means the tool could not do its job. The
distinction between `1` and `2` is what makes it usable in continuous
integration, where a finding about the project and a broken check call for
different responses.

# Statement of need

Artifact evaluation and badging programmes ask whether a repository's code
runs. Code-submission policies and reproducibility checklists, such as those
introduced at NeurIPS 2019 [@pineau2021], ask whether the code is available and
documented. Workflow managers such as Snakemake [@molder2021] guarantee that a
pipeline can be re-executed and that its steps are declared.

None of these asks the question a reader of a paper actually has: *does the
code still produce the number printed in the text?* Collberg and Proebsting
found that a substantial fraction of published computer systems research could
not even be built from its released code [@collberg2016], and survey evidence
suggests researchers are widely aware that reported results drift from the
work that produced them [@baker2016]. The specific mechanism is mundane. A
figure is computed, copied into a manuscript, and from that moment the two are
disconnected. The experiment is then improved, a dataset is filtered, a seed is
changed — and the manuscript keeps the old number, because nothing in the
toolchain knows the two were ever related.

`reprodiff` closes that particular gap by making the relationship explicit and
checkable. A citation is declared, not implied:

```toml
[[citation]]
document = "README.md"
source = "experiments/results/r5_external_validation.json"
path = "overall.dice_mean"
display = "{:.3f}"
```

This says the README must contain `0.578`, and that text must be
`overall.dice_mean` from that file rendered to three decimals. If the
experiment changes, the check fails. If someone edits the prose, the check
fails. Either way the failure names both sides.

Three design decisions distinguish it from a test suite that happens to compare
JSON files.

**Outputs are cleared before an experiment runs.** An experiment that silently
stops writing its result file would otherwise pass against the stale committed
copy sitting next to it. This is the failure most likely to be reported as a
success, so the tool deletes before it runs and restores afterwards in a
`finally` block, including when the run crashes.

**Exclusions are declared per experiment, and a weakened check is documented as
weakened.** Some results legitimately cannot reproduce field for field: a
timing measures the machine, not the code. Such an experiment declares the
fields to exclude, next to the experiment rather than as a global rule that
would quietly weaken every other comparison. The authors are then expected to
state in the manifest what a passing check still proves — because the tool's
central premise is that a green tick which means nothing is worse than no check
at all.

**It does not claim to be tamper-evidence.** The README lists this first among
its non-goals. `reprodiff` detects drift and mistakes; it does not detect a
determined author, since the committed results are ordinary files anyone can
edit. Work on nonrepudiable experimental results argues for cryptographic
attestations binding a result to the computation that produced it
[@keita2026], which is a stronger guarantee than this tool offers and a
different one. Presenting a re-run and a string comparison as integrity
enforcement would misrepresent what either can establish.

# Use and limitations

`reprodiff` was extracted from a research project in medical image analysis,
where it currently declares 18 experiments and binds 78 figures across four
documents to fields in committed result files. That project's experiments
include a re-analysis of a widely used breast ultrasound dataset
[@aldhabyani2020] in light of published defect reports [@pawlowska2023], a
setting where filtering decisions change headline numbers and the prose
describing them is easy to leave behind.

The tool has not yet been evaluated on projects other than the one it came
from, and the manifest must be written by hand: nothing infers citations from a
manuscript, and a figure nobody declares is a figure nobody checks. Its
comparison also assumes results serialise to JSON with stable field names.

# Acknowledgements

The example dataset and the defect report that motivated the citation check are
the work of their respective authors, cited above.

# References
