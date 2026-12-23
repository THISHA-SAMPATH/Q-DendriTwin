"""R1 — Defensible paired statistics for the kernel comparison.

M5.1 reported paired mean differences and t-statistics over 8 scaffold-grouped
splits, and concluded that the quantum kernel loses everywhere. The conclusion
is almost certainly right -- it won 0 of 120 comparisons -- but the *statistics*
as reported would not survive review, for three reasons:

1. **A t-statistic with n = 8 is fragile.** It assumes the paired differences
   are approximately normal, which 8 points cannot establish. A reviewer asks
   for a distribution-free companion; this adds the exact Wilcoxon signed-rank
   test, which at n = 8 has a smallest attainable two-sided p of 1/128 ~= 0.0078.
   That floor is itself worth stating: no amount of effect size can push an
   8-split Wilcoxon below it, which is an argument for more seeds, not for
   dropping the test.
2. **Fifteen comparisons were reported without correction.** Five training sizes
   times three controls. Uncorrected, the family-wise error rate is far above
   the nominal 5%. Holm-Bonferroni is applied here -- it is uniformly more
   powerful than Bonferroni and makes no independence assumption, which matters
   because the five training sizes are nested and therefore correlated.
3. **No effect size and no interval.** A t-statistic conflates magnitude with
   sample size. Cohen's d_z and a bias-corrected and accelerated (BCa) bootstrap
   interval on the paired difference say how *large* the deficit is, which is
   the thing a reader actually needs.

This script recomputes all of it from the cached per-split AUCs in
`results/m5_kernels.json`. It runs no kernel and needs no quantum simulation:
the 160 per-split measurements are already recorded, and re-deriving statistics
from recorded measurements is not a new experiment.

Run (training environment, needs SciPy):

    D:/qdt/envs/qdt-train/Scripts/python.exe experiments/r1_paired_statistics.py
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

import numpy as np
from scipy import stats

RESULTS = Path(__file__).parent / "results"
DEFAULT_SOURCE = RESULTS / "m5_kernels.json"

CONTROLS = ("rbf", "tanimoto", "linear")
TRAIN_SIZES = ("50", "100", "200", "400", "all")
BOOTSTRAP = 10_000
ALPHA = 0.05
#: Fixed so the intervals are reproducible. Chosen before running, not tuned.
SEED = 20261223


def paired_auc(records: Iterable[dict]) -> dict[tuple[str, str], dict[int, float]]:
    """Index AUC by (train_size, arm) -> {seed: auc}."""
    table: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
    for row in records:
        table[(str(row["train_size"]), row["arm"])][int(row["seed"])] = float(row["roc_auc"])
    return table


def differences(
    table: dict[tuple[str, str], dict[int, float]], size: str, control: str
) -> np.ndarray:
    """Quantum minus control, matched seed by seed.

    Matching on seed is the whole point. Both arms saw identical training rows,
    identical test rows and identical inner CV folds, so most of the variance is
    "this split is hard" -- which moves both arms together and cancels in the
    difference. Comparing across-seed standard deviations throws that away.
    """
    quantum = table[(size, "quantum")]
    other = table[(size, control)]
    seeds = sorted(set(quantum) & set(other))
    if not seeds:
        msg = f"no shared seeds for {size}/{control}"
        raise ValueError(msg)
    return np.array([quantum[s] - other[s] for s in seeds], dtype=float)


def bca_interval(
    sample: np.ndarray, *, rng: np.random.Generator, alpha: float = ALPHA
) -> tuple[float, float]:
    """BCa bootstrap interval for the mean of paired differences.

    Bias-corrected and accelerated rather than percentile: with n = 8 the
    sampling distribution of the mean is skewed enough that a plain percentile
    interval is noticeably off-centre.
    """
    n = sample.size
    observed = float(sample.mean())
    draws = rng.integers(0, n, size=(BOOTSTRAP, n))
    boot = sample[draws].mean(axis=1)

    #: Bias correction: how far the bootstrap mass sits below the observed value.
    below = float((boot < observed).mean())
    if below in (0.0, 1.0):
        #: Degenerate -- every resample fell on one side. Fall back to the
        #: percentile interval rather than returning an infinite z.
        lo, hi = np.percentile(boot, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        return float(lo), float(hi)
    z0 = stats.norm.ppf(below)

    #: Acceleration from the jackknife, which captures skew in the statistic.
    jack = np.array([np.delete(sample, i).mean() for i in range(n)])
    centred = jack.mean() - jack
    denom = 6.0 * (centred**2).sum() ** 1.5
    accel = 0.0 if denom == 0 else float((centred**3).sum() / denom)

    def endpoint(z: float) -> float:
        adjusted = z0 + (z0 + z) / (1 - accel * (z0 + z))
        return float(np.percentile(boot, 100 * stats.norm.cdf(adjusted)))

    return endpoint(stats.norm.ppf(alpha / 2)), endpoint(stats.norm.ppf(1 - alpha / 2))


def holm(pvalues: list[float]) -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values, order preserved.

    Uniformly more powerful than Bonferroni and valid under arbitrary
    dependence, which is required here: the five training sizes are nested
    subsets of the same splits and are therefore strongly correlated.
    """
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        scaled = (m - rank) * pvalues[idx]
        running = max(running, min(scaled, 1.0))
        adjusted[idx] = running
    return adjusted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
        help="Kernel result file to analyse. Defaults to the published 8-seed run.",
    )
    args = parser.parse_args()
    source: Path = args.source
    output = RESULTS / f"r1_paired_statistics_{source.stem}.json"

    payload = json.loads(source.read_text(encoding="utf-8"))
    table = paired_auc(payload["records"])
    rng = np.random.default_rng(SEED)

    rows = []
    for size in TRAIN_SIZES:
        for control in CONTROLS:
            diff = differences(table, size, control)
            n = diff.size
            mean = float(diff.mean())
            #: ddof=1: these 8 splits are a sample, not the population.
            sd = float(diff.std(ddof=1))

            t_stat, t_p = stats.ttest_rel(
                [table[(size, "quantum")][s] for s in sorted(table[(size, "quantum")])],
                [table[(size, control)][s] for s in sorted(table[(size, control)])],
            )
            #: Exact, not the normal approximation: n = 8 is far too small for it.
            wilcoxon = stats.wilcoxon(diff, method="exact", alternative="two-sided")
            lo, hi = bca_interval(diff, rng=rng)

            rows.append(
                {
                    "train_size": size,
                    "control": control,
                    "n_splits": n,
                    "mean_difference": mean,
                    "sd": sd,
                    "cohens_dz": mean / sd if sd else float("nan"),
                    "bca_lower": lo,
                    "bca_upper": hi,
                    "t": float(t_stat),
                    "p_t": float(t_p),
                    "p_wilcoxon": float(wilcoxon.pvalue),
                    "quantum_wins": int((diff > 0).sum()),
                }
            )

    for key, adj in (("p_t_holm", "p_t"), ("p_wilcoxon_holm", "p_wilcoxon")):
        for row, value in zip(rows, holm([r[adj] for r in rows]), strict=True):
            row[key] = value

    wilcoxon_floor = 2.0 / 2 ** min(r["n_splits"] for r in rows)
    out = {
        "source": source.name,
        "method": {
            "pairing": "matched on split seed; both arms saw identical folds",
            "interval": f"BCa bootstrap, {BOOTSTRAP} resamples, seed {SEED}",
            "correction": f"Holm-Bonferroni across {len(rows)} comparisons",
            "wilcoxon": "exact two-sided signed-rank",
        },
        "limits": {
            "wilcoxon_two_sided_floor": wilcoxon_floor,
            "note": (
                "With 8 paired splits the exact signed-rank test cannot report a "
                "two-sided p below 2/2**8. Every comparison here sits at that "
                "floor, so the Wilcoxon p-values are censored, not precise: they "
                "say the deficit is consistent, not how unlikely it is. "
                "Tightening this needs more seeds, not a different test."
            ),
        },
        "comparisons": rows,
        "summary": {
            "comparison_rows": len(rows),
            "paired_comparisons": len(rows) * min(r["n_splits"] for r in rows),
            "quantum_wins": sum(r["quantum_wins"] for r in rows),
            "significant_after_holm_t": sum(r["p_t_holm"] < ALPHA for r in rows),
            "significant_after_holm_wilcoxon": sum(r["p_wilcoxon_holm"] < ALPHA for r in rows),
            "largest_deficit": min(r["mean_difference"] for r in rows),
            "smallest_deficit": max(r["mean_difference"] for r in rows),
        },
    }
    output.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    print(
        f"{'n':>5} {'control':<10} {'diff':>8} {'95% BCa':>18} {'d_z':>7} "
        f"{'p(t) Holm':>11} {'p(W) Holm':>11}"
    )
    for r in rows:
        print(
            f"{r['train_size']:>5} {r['control']:<10} {r['mean_difference']:>8.3f} "
            f"[{r['bca_lower']:>7.3f},{r['bca_upper']:>7.3f}] {r['cohens_dz']:>7.2f} "
            f"{r['p_t_holm']:>11.2e} {r['p_wilcoxon_holm']:>11.2e}"
        )
    print(f"\nwrote {output}")
    splits = min(r["n_splits"] for r in rows)
    print(
        f"quantum wins: {out['summary']['quantum_wins']} of "
        f"{len(rows) * splits} paired comparisons ({len(rows)} x {splits} splits)"
    )
    print(f"exact Wilcoxon two-sided floor at n={splits}: {wilcoxon_floor:.2e}")


if __name__ == "__main__":
    main()
