"""M6 — 3D coordinates for the ranked compounds, computed once and recorded.

RDKit lives in the training environment and not in the serving one (ADR-0002),
so conformers are generated here and shipped as data, exactly as the trained
models are. The API serves the recorded file; it never embeds a molecule per
request.

**What a conformer in this file is, and is not.**

Each structure is one low-energy conformer produced by ETKDGv3 and relaxed with
MMFF94. That is a *computed* geometry, not an experimentally determined one. No
crystal structure, NMR ensemble or docked pose contributed to it. A drug-like
molecule with this many rotatable bonds occupies a whole ensemble of shapes in
solution; this is one member of that ensemble, chosen by an energy model, and
the viewer says so rather than implying it is "the" shape of the compound.

The SMILES, by contrast, is the structure as recorded in the BACE dataset. It
is not computed here and is not altered: the atoms and bonds drawn are the ones
the source gives. Only their positions are ours.

Hydrogens are added for the embedding, because geometry is wrong without them,
and removed before recording. Ball-and-stick drawings of drug-like molecules
conventionally omit them, and keeping ~45 extra atoms per molecule would treble
the payload to draw sticks nobody reads. The heavy-atom skeleton is complete.

Reproducible: fixed seed, deterministic embedding. Reruns produce identical
coordinates on the same RDKit version, which the recorded version lets a reader
check.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import rdkit
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

RESULTS = Path(__file__).resolve().parent / "results"
SEED = 20261224
#: MMFF is iterative; this is generous enough that a non-convergence is a real
#: property of the molecule rather than an impatient budget, and it is recorded
#: per compound either way.
MAX_ITERS = 2000

#: Suppress RDKit's per-molecule chatter. Failures are collected and reported
#: explicitly below, so silencing the logger hides nothing that matters.
RDLogger.DisableLog("rdApp.*")


def conformer(smiles: str) -> dict | None:
    """One relaxed conformer, or None if the structure cannot be embedded.

    Returning None rather than raising is deliberate: a molecule that will not
    embed is a fact to record and show, not a reason to abandon the other 55.
    """
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None

    with_h = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = SEED
    if AllChem.EmbedMolecule(with_h, params) != 0:
        return None

    # 0 means MMFF converged within the budget. A non-zero result still leaves a
    # usable geometry -- it is recorded so the viewer can say so rather than
    # present an unrelaxed structure as a relaxed one.
    converged = AllChem.MMFFOptimizeMolecule(with_h, maxIters=MAX_ITERS) == 0
    heavy = Chem.RemoveHs(with_h)
    conf = heavy.GetConformer()

    positions = []
    elements = []
    for atom in heavy.GetAtoms():
        point = conf.GetAtomPosition(atom.GetIdx())
        elements.append(atom.GetSymbol())
        positions.append([round(point.x, 3), round(point.y, 3), round(point.z, 3)])

    bonds = [
        [
            bond.GetBeginAtomIdx(),
            bond.GetEndAtomIdx(),
            #: Aromatic bonds are recorded as 4 rather than collapsed to 1 or
            #: 1.5. The viewer draws them as one stick, but a reader asking
            #: whether a ring is aromatic should get the structure's answer and
            #: not the drawing's convenience.
            4 if bond.GetIsAromatic() else int(bond.GetBondTypeAsDouble()),
        ]
        for bond in heavy.GetBonds()
    ]

    return {
        "elements": elements,
        "positions": positions,
        "bonds": bonds,
        "formula": rdMolDescriptors.CalcMolFormula(heavy),
        "mmff_converged": converged,
        # Deterministic functions of the structure, not measurements of a
        # compound's behaviour. They describe the molecule drawn, and say
        # nothing about whether it does anything in a patient.
        "descriptors": {
            "molecular_weight": round(Descriptors.MolWt(heavy), 2),
            "clogp": round(Descriptors.MolLogP(heavy), 2),
            "tpsa": round(Descriptors.TPSA(heavy), 2),
            "h_donors": Descriptors.NumHDonors(heavy),
            "h_acceptors": Descriptors.NumHAcceptors(heavy),
            "rotatable_bonds": Descriptors.NumRotatableBonds(heavy),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, default=RESULTS / "m5_screen.json")
    parser.add_argument("--out", type=Path, default=RESULTS / "m6_conformers.json")
    args = parser.parse_args()

    screen = json.loads(args.screen.read_text(encoding="utf-8"))

    # Every backend's ranking, merged: the UI lets a reader switch backends, and
    # a compound that appears only in the Tanimoto top-25 still has to be
    # drawable when they do.
    wanted: dict[str, str] = {}
    for arm in screen["backends"].values():
        for compound in arm["ranked"]:
            wanted[str(compound["cid"])] = str(compound["smiles"])

    structures = {}
    failed = []
    for cid, smiles in sorted(wanted.items()):
        built = conformer(smiles)
        if built is None:
            failed.append(cid)
            continue
        structures[cid] = {"cid": cid, "smiles": smiles, **built}

    unconverged = [c for c, s in structures.items() if not s["mmff_converged"]]
    payload = {
        "target": screen["target"],
        "seed": SEED,
        "rdkit_version": rdkit.__version__,
        "method": "ETKDGv3 embedding, MMFF94 relaxation, hydrogens removed",
        "n_requested": len(wanted),
        "n_embedded": len(structures),
        "n_failed": len(failed),
        "n_unconverged": len(unconverged),
        "failed_cids": sorted(failed),
        "unconverged_cids": sorted(unconverged),
        "structures": structures,
    }

    args.out.parent.mkdir(exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1), encoding="utf-8")

    atoms = sum(len(s["elements"]) for s in structures.values())
    print(
        f"{len(structures)}/{len(wanted)} embedded, {len(failed)} failed, "
        f"{len(unconverged)} did not converge; {atoms} heavy atoms total"
    )
    print(f"-> {args.out} ({args.out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
