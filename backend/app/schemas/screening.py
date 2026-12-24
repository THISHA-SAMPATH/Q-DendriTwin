"""Request and response models for Module 3 — molecular screening.

Provenance here is mostly **DERIVED**, and that is a meaningful difference from
Module 2. The QKD figures are SIMULATED because no quantum channel exists; these
figures are computed from real measured IC50 values for real compounds assayed
against BACE-1, so they are derived from measurement, not invented by a
simulation.

What is simulated is the *circuit*, and only the circuit's shape is reported:
qubit count and depth are labelled SIMULATED with a note, because they describe
a software simulation of a quantum device rather than anything measured.

The one thing these responses must never imply is efficacy. A rank is a
statement about structural similarity to compounds measured active in one assay
-- not a binding affinity, not a docking result, and not a reason to synthesise
anything.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import QDTModel, Quantity

#: Kernels the API will serve. `quantum` is the blueprint's ZZFeatureMap
#: fidelity kernel; the other two are the classical controls it is measured
#: against.
BACKEND_NAMES = ("quantum", "rbf", "tanimoto")

#: The only target this project holds assay data for.
TARGET_NAMES = ("BACE1",)

MIN_TOP_K = 1
MAX_TOP_K = 25


class ScoredCompoundData(QDTModel):
    """One ranked candidate."""

    rank: int = Field(description="1 is the model's best candidate.")
    source_id: str = Field(description="Identifier from the source assay record.")
    smiles: str = Field(description="Structure as a SMILES string.")
    score: Quantity = Field(
        description=(
            "SVM decision margin. A similarity-to-known-actives score, not a "
            "binding affinity and not a predicted potency."
        )
    )
    known_label: int | None = Field(
        default=None,
        description=(
            "Measured activity of this compound, 1 active or 0 inactive. These "
            "candidates are held-out assay records, so the ranking can be "
            "checked rather than asserted. Null means unknown, never inactive."
        ),
    )


class MoleculeData(QDTModel):
    """One recorded 3D structure, for drawing rather than for inference.

    The split of provenance inside this model is the point of it. The atoms and
    bonds come from the source dataset's SMILES and are not ours. The *positions*
    are computed, and are labelled SIMULATED rather than derived: a conformer is
    a model's answer to "what shape might this adopt", not a reading taken off a
    molecule.
    """

    cid: str = Field(description="Identifier from the source assay record.")
    smiles: str = Field(description="Structure as recorded in the source dataset.")
    formula: str = Field(description="Molecular formula of the structure drawn.")
    elements: list[str] = Field(
        description="Element symbol per atom, heavy atoms only; hydrogens are omitted."
    )
    positions: list[list[float]] = Field(
        description=(
            "Atom coordinates in angstroms, one [x, y, z] per element. SIMULATED: "
            "one low-energy conformer from an ETKDGv3 embedding relaxed with "
            "MMFF94, not an experimentally determined structure. A molecule with "
            "this many rotatable bonds occupies an ensemble of shapes in "
            "solution; this is one member of it."
        )
    )
    bonds: list[list[int]] = Field(
        description=(
            "Bonds as [atom index, atom index, order], where order 4 means "
            "aromatic. From the source structure, not inferred from distances."
        )
    )
    mmff_converged: bool = Field(
        description=(
            "Whether MMFF94 relaxation converged within its iteration budget. "
            "False leaves a usable but less relaxed geometry, and is reported "
            "rather than hidden."
        )
    )
    descriptors: dict[str, Quantity] = Field(
        description=(
            "Computed physicochemical descriptors. Deterministic functions of "
            "the structure, not measurements of the compound's behaviour, and "
            "no evidence of activity in anything."
        )
    )
    method: str = Field(description="How the coordinates were produced.")
    rdkit_version: str = Field(description="The toolkit version that produced them.")
    note: str = Field(description="What this structure is and is not.")


class ScreeningData(QDTModel):
    """A ranked candidate list and how well the ranking actually did."""

    target: str
    backend: str
    compounds: list[ScoredCompoundData]
    roc_auc: Quantity = Field(
        description=(
            "Over the whole candidate set, not the truncated top-K shown. "
            "Carries a bootstrap interval."
        )
    )
    enrichment_at_k: Quantity | None = Field(
        default=None,
        description=(
            "Hit rate in the returned top-K divided by the base rate of actives "
            "among the candidates. The number a screening campaign cares about: "
            "a good AUC still permits a top-10 list with nothing in it."
        ),
    )
    n_candidates: Quantity
    n_qubits: Quantity | None = None
    circuit_depth: Quantity | None = None
    pca_explained_variance: Quantity | None = Field(
        default=None,
        description=(
            "Fraction of fingerprint variance surviving compression to the "
            "qubit budget. Null for backends that do not compress."
        ),
    )
    wall_clock_s: Quantity
    source: str = Field(
        description="Where these figures came from, e.g. recorded:m5_screen.json."
    )
    note: str


class BenchmarkArmData(QDTModel):
    """One kernel's score at one training-set size."""

    arm: str
    mean_roc_auc: Quantity
    n_splits: int


class BenchmarkPointData(QDTModel):
    """Every arm at one training-set size."""

    train_size: str = Field(description="Number of training compounds, or 'all'.")
    n_train: int
    arms: list[BenchmarkArmData]


class BenchmarkData(QDTModel):
    """The quantum-versus-classical comparison.

    Four arms, not two. The blueprint asks only for quantum against RBF on the
    same compressed features; `tanimoto` and `linear` use the full 2,048-bit
    fingerprint with no compression at all, and they are what says whether the
    qubit budget was worth paying. Reporting the first comparison without the
    second would be reporting a win over an opponent handicapped the same way.
    """

    dataset: str
    n_compounds: Quantity
    n_active: Quantity
    label_agreement_with_pic50: Quantity = Field(
        description=(
            "How often the dataset's own binary label matches the pIC50 "
            "threshold it encodes. Reported rather than silently corrected."
        )
    )
    points: list[BenchmarkPointData]
    n_qubits: Quantity
    circuit_depth: Quantity
    pca_explained_variance: Quantity
    kernel_shortcut_max_error: Quantity = Field(
        description=(
            "Largest disagreement between the matrix-product kernel and the "
            "textbook pairwise-circuit construction. Machine precision."
        )
    )
    split: str
    seeds: list[int]
    source: str
    note: str
