"""SMILES to a vector the kernels can use.

Two steps, and the second one is where the science is at risk.

1. **Morgan fingerprint.** A 2048-bit binary vector recording which circular
   substructures occur around each atom. Sparse: a drug-like molecule sets
   roughly 25-60 of the 2048 bits.

2. **PCA to six dimensions**, because the blueprint budgets six qubits.

Step 2 throws away most of the information in step 1, and this module measures
exactly how much rather than assuming it is acceptable. PCA on sparse binary
data is a poor fit -- the components are dense linear combinations of bits that
individually mean "this substructure is present" -- so `FeatureSpace` reports
the retained variance and the experiments quote it next to every result that
depends on it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFingerprintGenerator

Array = NDArray[np.float64]

#: Blueprint-specified fingerprint size and radius.
FINGERPRINT_BITS = 2048
FINGERPRINT_RADIUS = 2

#: RDKit prints parse failures to stderr by default; we raise instead.
RDLogger.DisableLog("rdApp.*")


def parse(smiles: str) -> Chem.Mol:
    molecule = Chem.MolFromSmiles(smiles)
    if molecule is None:
        raise ValueError(f"RDKit could not parse SMILES: {smiles!r}")
    return molecule


def morgan_matrix(
    smiles: list[str],
    *,
    bits: int = FINGERPRINT_BITS,
    radius: int = FINGERPRINT_RADIUS,
) -> Array:
    """Stack Morgan fingerprints into an (n, bits) float matrix of 0s and 1s."""
    generator = rdFingerprintGenerator.GetMorganGenerator(radius=radius, fpSize=bits)
    out = np.zeros((len(smiles), bits), dtype=np.float64)
    for row, text in enumerate(smiles):
        fingerprint = generator.GetFingerprint(parse(text))
        out[row, list(fingerprint.GetOnBits())] = 1.0
    return out


@dataclass(frozen=True, slots=True)
class FeatureSpace:
    """A fitted PCA projection, carrying the cost of the projection with it.

    `explained_variance` is not decoration. Six components of a 2048-bit sparse
    binary matrix retain a small fraction of its variance, and any result
    computed in this space has to be read in that light.
    """

    mean: Array
    components: Array
    explained_variance_ratio: Array
    n_components: int
    #: Per-column scaling applied after projection, so angle encoding lands in
    #: a sensible range rather than being dominated by the first component.
    scale_min: Array
    scale_max: Array

    @property
    def explained_variance(self) -> float:
        return float(self.explained_variance_ratio.sum())

    def transform(self, fingerprints: Array) -> Array:
        """Project, then map each component onto [0, pi].

        The range matters: these values become rotation angles. Left unscaled,
        the first component's larger spread would dominate the feature map and
        the remaining five would barely rotate anything. Clipped rather than
        extrapolated, so a test molecule outside the training range saturates
        instead of wrapping around the Bloch sphere into a nonsense angle.
        """
        projected = (fingerprints - self.mean) @ self.components.T
        span = np.where(self.scale_max > self.scale_min, self.scale_max - self.scale_min, 1.0)
        unit = np.clip((projected - self.scale_min) / span, 0.0, 1.0)
        return unit * np.pi


def fit_feature_space(fingerprints: Array, *, n_components: int = 6) -> FeatureSpace:
    """Fit PCA on the TRAINING fingerprints only.

    Fitting on everything would leak the test set's structure into the
    projection, which inflates every downstream score. The caller is
    responsible for passing training rows only; `experiments/m5_kernels.py`
    refits inside each split for exactly this reason.
    """
    if fingerprints.ndim != 2:
        raise ValueError(f"expected a 2-D fingerprint matrix, got shape {fingerprints.shape}")
    if n_components > min(fingerprints.shape):
        raise ValueError(
            f"cannot take {n_components} components from a "
            f"{fingerprints.shape[0]}x{fingerprints.shape[1]} matrix"
        )

    mean = fingerprints.mean(axis=0)
    centred = fingerprints - mean
    # SVD rather than an eigendecomposition of the covariance: 2048x2048 is
    # needlessly large when there are only ~1500 rows, and SVD is better
    # conditioned on near-singular data, which sparse binary data is.
    _, singular, right = np.linalg.svd(centred, full_matrices=False)
    components = right[:n_components]

    variance = singular**2 / max(len(fingerprints) - 1, 1)
    total = variance.sum()
    ratio = (variance[:n_components] / total) if total > 0 else np.zeros(n_components)

    projected = centred @ components.T
    return FeatureSpace(
        mean=mean,
        components=components,
        explained_variance_ratio=ratio,
        n_components=n_components,
        scale_min=projected.min(axis=0),
        scale_max=projected.max(axis=0),
    )
