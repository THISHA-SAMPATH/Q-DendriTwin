"""Module 3 endpoints — molecular screening and the kernel benchmark.

Two endpoints with different jobs.

`/screening/ranking` returns the ranked candidate list a reader would act on,
and the figures that say whether the ranking is any good -- ROC-AUC with an
interval, and enrichment over the base rate. The candidates are **held-out
assayed compounds**, so each carries its measured label and the ranking can be
checked rather than asserted.

`/screening/benchmark` returns the comparison this module exists to make: the
blueprint's quantum kernel against classical controls, across training-set
sizes. It is served because the honest answer to "is the quantum kernel worth
it" is a table, not a badge.

Neither endpoint says anything about efficacy, and the `note` on both says so.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.adapters.conformers import ConformerStore
from app.adapters.registry import Adapters
from app.config import REPO_ROOT, Settings, get_settings
from app.db.session import get_session
from app.dependencies import get_adapters
from app.errors import NotFoundError
from app.runs import create_run
from app.schemas.common import Envelope, Provenance, Quantity
from app.schemas.screening import (
    BACKEND_NAMES,
    MAX_TOP_K,
    MIN_TOP_K,
    TARGET_NAMES,
    BenchmarkArmData,
    BenchmarkData,
    BenchmarkPointData,
    MoleculeData,
    ScoredCompoundData,
    ScreeningData,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/screening", tags=["screening"])

KERNELS_RESULTS = REPO_ROOT / "experiments" / "results" / "m5_kernels.json"

_RANK_NOTE = (
    "A rank is similarity to compounds measured active against this target in "
    "one assay. It is not a binding affinity, not a docking score, and not "
    "evidence of efficacy. Nothing here supports selecting a compound for "
    "synthesis or testing."
)

_BENCHMARK_NOTE = (
    "No quantum advantage is claimed or observed. At six qubits the feature map "
    "is exactly classically simulable -- this platform simulates it with a dense "
    "matrix product -- so a difference between arms is a difference between two "
    "similarity functions, nothing more."
)

#: Circuit shape describes a simulated device, so it is labelled as simulated
#: rather than measured, with a note saying which.
_CIRCUIT_NOTE = "circuit configuration of a software simulation, not a measurement"


def _derived(
    value: float,
    unit: str | None = None,
    note: str | None = None,
    ci: tuple[float, float] | None = None,
) -> Quantity:
    return Quantity(
        value=value,
        unit=unit,
        provenance=Provenance.DERIVED,
        note=note,
        ci_low=None if ci is None else ci[0],
        ci_high=None if ci is None else ci[1],
    )


def _circuit(value: float, unit: str | None = None) -> Quantity:
    return Quantity(value=value, unit=unit, provenance=Provenance.SIMULATED, note=_CIRCUIT_NOTE)


@router.get("/ranking", response_model=Envelope[ScreeningData])
def ranking(
    backend: str = Query(
        default="quantum",
        description=f"Kernel to rank with. One of: {', '.join(BACKEND_NAMES)}.",
    ),
    target: str = Query(default="BACE1", description="Protein target."),
    top_k: int = Query(default=10, ge=MIN_TOP_K, le=MAX_TOP_K),
    adapters: Adapters = Depends(get_adapters),
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
) -> Envelope[ScreeningData]:
    if backend not in BACKEND_NAMES:
        raise NotFoundError(
            f"unknown backend {backend!r}; available: {', '.join(BACKEND_NAMES)}"
        )
    if target not in TARGET_NAMES:
        raise NotFoundError(
            f"no assay data for target {target!r}; this project has measured "
            f"compounds for {', '.join(TARGET_NAMES)} only"
        )

    try:
        result = adapters.screener.screen(target=target, backend=backend, top_k=top_k)
    except FileNotFoundError as error:
        raise NotFoundError(str(error)) from error
    except ValueError as error:
        raise NotFoundError(str(error)) from error

    run = create_run(session, settings, model_version=f"{backend}-kernel-v1")
    data = ScreeningData(
        target=target,
        backend=result.backend,
        compounds=[
            ScoredCompoundData(
                rank=c.rank,
                source_id=c.source_id,
                smiles=c.smiles,
                score=_derived(c.score, note="SVM decision margin"),
                known_label=c.known_label,
            )
            for c in result.compounds
        ],
        roc_auc=_derived(
            result.roc_auc,
            unit="ROC AUC",
            note="over the whole candidate set, not the top-K shown",
            ci=(result.ci_low, result.ci_high),
        ),
        enrichment_at_k=(
            None
            if result.enrichment_at_k is None
            else _derived(
                result.enrichment_at_k,
                unit="x base rate",
                note=f"hit rate in the top {len(result.compounds)} over the base rate",
            )
        ),
        n_candidates=_derived(result.n_compounds, unit="compounds"),
        n_qubits=None if result.n_qubits is None else _circuit(result.n_qubits),
        circuit_depth=(
            None
            if result.circuit_depth is None
            else _circuit(result.circuit_depth, unit="gate layers")
        ),
        pca_explained_variance=(
            None
            if result.pca_explained_variance is None
            else _derived(
                result.pca_explained_variance,
                note="fraction of fingerprint variance surviving compression",
            )
        ),
        wall_clock_s=_derived(result.wall_clock_s, unit="s"),
        source=result.source,
        note=_RANK_NOTE,
    )
    return Envelope(data=data, run=run)


def _load_benchmark(path: Path) -> dict:
    if not path.exists():
        raise NotFoundError(
            f"No recorded kernel benchmark at {path}. "
            f"Run `python experiments/m5_kernels.py` first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/benchmark", response_model=Envelope[BenchmarkData])
def benchmark(
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
) -> Envelope[BenchmarkData]:
    record = _load_benchmark(KERNELS_RESULTS)
    dataset = record["dataset"]
    method = record["method"]

    points: list[BenchmarkPointData] = []
    for size, arms in record["summary"].items():
        rows = [r for r in record["records"] if str(r["train_size"]) == size]
        n_train = int(rows[0]["n_train"]) if rows else 0
        points.append(
            BenchmarkPointData(
                train_size=size,
                n_train=n_train,
                arms=[
                    BenchmarkArmData(
                        arm=arm,
                        mean_roc_auc=_derived(
                            stats["mean"],
                            unit="ROC AUC",
                            note=(
                                f"mean over {stats['n_splits']} scaffold-grouped "
                                f"splits; SD {stats['std']:.3f}"
                            ),
                        ),
                        n_splits=int(stats["n_splits"]),
                    )
                    for arm, stats in arms.items()
                ],
            )
        )

    run = create_run(session, settings, model_version="kernel-benchmark-v1")
    data = BenchmarkData(
        dataset=dataset["name"],
        n_compounds=_derived(dataset["n_compounds"], unit="compounds"),
        n_active=_derived(dataset["n_active"], unit="compounds"),
        label_agreement_with_pic50=_derived(
            dataset["label_agreement_with_pic50"],
            note=(
                f"{dataset['label_disagreements']} of {dataset['n_compounds']} "
                f"published labels disagree with the pIC50 threshold they encode"
            ),
        ),
        points=points,
        n_qubits=_circuit(method["n_qubits"]),
        circuit_depth=_circuit(method["circuit_depth"], unit="gate layers"),
        pca_explained_variance=_derived(
            method["pca_explained_variance_mean"],
            note="mean across splits; the rest of the fingerprint is discarded",
        ),
        kernel_shortcut_max_error=_derived(
            method["kernel_shortcut_max_error"],
            note="matrix-product kernel vs pairwise circuits; machine precision",
        ),
        split=method["split"],
        seeds=list(method["seeds"]),
        source="recorded:m5_kernels.json",
        note=_BENCHMARK_NOTE,
    )
    return Envelope(data=data, run=run)


#: Said on every structure, because the drawing is the most persuasive thing
#: this module produces and the least evidential. A ranked, rendered molecule
#: looks like a discovery; it is a similarity score and a computed shape.
_STRUCTURE_NOTE = (
    "Atoms and bonds are the structure recorded in the source assay dataset. "
    "The coordinates are computed: one low-energy conformer, not a measured "
    "geometry and not a binding pose -- nothing here was docked against BACE1 "
    "or any other protein. Ranking position reflects similarity to known "
    "actives and is not evidence that a compound does anything in a patient."
)


def _structures(settings: Settings) -> ConformerStore:
    """The recorded structure store.

    Built here rather than in the adapter registry, and identical under the
    fake adapter set, because there is deliberately no fake variant: a
    fabricated molecule is exactly the thing this project must never serve. A
    reader looking at a rendered structure is owed the real one or none.
    """
    return ConformerStore(settings.results_dir)


@router.get("/molecule/{cid}", response_model=Envelope[MoleculeData])
def molecule(
    cid: str,
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
) -> Envelope[MoleculeData]:
    """The recorded 3D structure of one ranked compound."""
    store = _structures(settings)
    try:
        structure = store.get(cid)
    except FileNotFoundError as error:
        raise NotFoundError(str(error)) from error
    except KeyError as error:
        raise NotFoundError(str(error).strip('"')) from error

    run = create_run(session, settings, model_version=f"conformer-{store.rdkit_version}")
    data = MoleculeData(
        cid=structure.cid,
        smiles=structure.smiles,
        formula=structure.formula,
        elements=list(structure.elements),
        positions=[list(p) for p in structure.positions],
        bonds=[list(b) for b in structure.bonds],
        mmff_converged=structure.mmff_converged,
        descriptors={
            name: _derived(value, unit=_DESCRIPTOR_UNITS.get(name))
            for name, value in structure.descriptors.items()
        },
        method=store.method,
        rdkit_version=store.rdkit_version,
        note=_STRUCTURE_NOTE,
    )
    return Envelope(data=data, run=run)


#: Only where a unit genuinely exists. clogp is a log ratio and h_donors is a
#: count; inventing "units" for them would be the same error this project
#: refuses elsewhere.
_DESCRIPTOR_UNITS = {"molecular_weight": "g/mol", "tpsa": "A^2"}
