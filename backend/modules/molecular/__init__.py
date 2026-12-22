"""Module 3 — hybrid quantum molecular screener.

Ranks candidate compounds against a protein target by combining RDKit Morgan
fingerprints with either a PennyLane quantum kernel or a classical kernel, and
measures whether the quantum kernel is worth anything.

**No quantum advantage is claimed anywhere in this module.** At six to eight
qubits the feature map is exactly classically simulable -- this module in fact
simulates it with a dense matrix product -- so any difference in accuracy is a
difference between two kernel functions, not evidence of quantum speedup or
quantum capability. See docs/SCIENTIFIC_LIMITATIONS.md.
"""
