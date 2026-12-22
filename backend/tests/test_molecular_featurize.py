"""Featurisation, splitting, and the thing most likely to be quietly wrong:
whether the six-dimensional projection the blueprint budgets for is honest
about what it discards.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("rdkit")

from modules.molecular.featurize import (
    FINGERPRINT_BITS,
    fit_feature_space,
    morgan_matrix,
    parse,
)
from modules.molecular.splits import (
    grouped_random_split,
    scaffold_of,
    scaffold_split,
)

ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
CAFFEINE = "Cn1cnc2c1c(=O)n(C)c(=O)n2C"
PARACETAMOL = "CC(=O)Nc1ccc(O)cc1"
IBUPROFEN = "CC(C)Cc1ccc(cc1)C(C)C(=O)O"
NAPROXEN = "COc1ccc2cc(ccc2c1)C(C)C(=O)O"
NICOTINE = "CN1CCC[C@H]1c1cccnc1"
MORPHINE = "CN1CC[C@]23c4c5ccc(O)c4O[C@H]2[C@@H](O)C=C[C@H]3[C@H]1C5"
QUININE = "COc1ccc2nccc([C@@H](O)[C@@H]3C[C@@H]4CCN3C[C@@H]4C=C)c2c1"
WARFARIN = "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O"


class TestParsing:
    def test_a_valid_molecule_parses(self) -> None:
        assert parse(ASPIRIN).GetNumAtoms() == 13

    def test_an_invalid_smiles_raises_rather_than_returning_none(self) -> None:
        # RDKit returns None for a bad parse. Letting that through produces a
        # crash several frames away from the actual cause.
        with pytest.raises(ValueError, match="could not parse"):
            parse("this is not a molecule")


class TestMorganFingerprints:
    def test_the_matrix_has_one_row_per_molecule_and_2048_columns(self) -> None:
        matrix = morgan_matrix([ASPIRIN, CAFFEINE, PARACETAMOL])
        assert matrix.shape == (3, FINGERPRINT_BITS)

    def test_every_entry_is_zero_or_one(self) -> None:
        matrix = morgan_matrix([ASPIRIN, CAFFEINE])
        assert set(np.unique(matrix)) <= {0.0, 1.0}

    def test_fingerprints_are_sparse(self) -> None:
        # A drug-like molecule sets a few dozen of 2048 bits. If this ever
        # approached density, PCA on the result would mean something different.
        matrix = morgan_matrix([ASPIRIN, CAFFEINE, PARACETAMOL, IBUPROFEN])
        assert (matrix.sum(axis=1) < 100).all()
        assert (matrix.sum(axis=1) > 5).all()

    def test_the_same_molecule_gives_the_same_fingerprint(self) -> None:
        a = morgan_matrix([ASPIRIN])
        b = morgan_matrix([ASPIRIN])
        assert np.array_equal(a, b)

    def test_different_molecules_give_different_fingerprints(self) -> None:
        matrix = morgan_matrix([ASPIRIN, CAFFEINE])
        assert not np.array_equal(matrix[0], matrix[1])

    def test_structurally_similar_molecules_share_more_bits(self) -> None:
        # Ibuprofen and naproxen are both arylpropionic acids; caffeine is a
        # xanthine. If this ordering failed, the fingerprint would not be
        # encoding structure at all.
        matrix = morgan_matrix([IBUPROFEN, NAPROXEN, CAFFEINE])
        assert matrix[0] @ matrix[1] > matrix[0] @ matrix[2]


class TestFeatureSpace:
    @staticmethod
    def _matrix() -> np.ndarray:
        rng = np.random.default_rng(0)
        # Sparse binary, like real fingerprints.
        return (rng.random((60, FINGERPRINT_BITS)) < 0.03).astype(np.float64)

    def test_transform_maps_onto_the_angle_range(self) -> None:
        matrix = self._matrix()
        space = fit_feature_space(matrix, n_components=6)
        projected = space.transform(matrix)
        assert projected.shape == (60, 6)
        assert projected.min() >= 0.0
        assert projected.max() <= np.pi + 1e-12

    def test_a_point_outside_the_training_range_saturates(self) -> None:
        # Rather than wrapping past pi into an angle that means something else
        # entirely on the Bloch sphere.
        matrix = self._matrix()
        space = fit_feature_space(matrix, n_components=6)
        extreme = space.transform(np.ones((1, FINGERPRINT_BITS)))
        assert extreme.min() >= 0.0
        assert extreme.max() <= np.pi + 1e-12

    def test_explained_variance_is_reported_and_below_one(self) -> None:
        space = fit_feature_space(self._matrix(), n_components=6)
        assert 0.0 < space.explained_variance < 1.0

    def test_more_components_retain_more_variance(self) -> None:
        matrix = self._matrix()
        few = fit_feature_space(matrix, n_components=4).explained_variance
        many = fit_feature_space(matrix, n_components=16).explained_variance
        assert many > few

    def test_asking_for_more_components_than_rank_raises(self) -> None:
        with pytest.raises(ValueError, match="cannot take"):
            fit_feature_space(np.zeros((5, 10)), n_components=20)

    def test_a_one_dimensional_input_is_refused(self) -> None:
        with pytest.raises(ValueError, match="2-D"):
            fit_feature_space(np.zeros(10), n_components=2)


class TestScaffolds:
    def test_ibuprofen_and_naproxen_have_different_scaffolds(self) -> None:
        assert scaffold_of(IBUPROFEN) != scaffold_of(NAPROXEN)

    def test_a_scaffold_strips_side_chains(self) -> None:
        # Aspirin's scaffold is its benzene ring; the ester and acid go.
        assert scaffold_of(ASPIRIN) == "c1ccccc1"

    def test_the_generic_scaffold_merges_rings_that_differ_only_in_atoms(self) -> None:
        pyridine = scaffold_of("c1ccncc1", generic=True)
        benzene = scaffold_of("c1ccccc1", generic=True)
        assert pyridine == benzene


class TestSplitting:
    @staticmethod
    def _data() -> tuple[list[str], np.ndarray]:
        # Nine distinct scaffolds, not five. With only five groups and a 20%
        # test target there are just three reachable partitions, so two
        # different seeds collide often enough to make a randomness test
        # flaky -- which is a property of the fixture, not of the splitter.
        molecules = [
            ASPIRIN,
            CAFFEINE,
            PARACETAMOL,
            IBUPROFEN,
            NAPROXEN,
            NICOTINE,
            MORPHINE,
            QUININE,
            WARFARIN,
        ]
        smiles = molecules * 5
        labels = np.array([1, 0, 1, 0, 1, 0, 1, 0, 1] * 5)
        return smiles, labels

    def test_a_scaffold_never_appears_on_both_sides(self) -> None:
        # The entire point: analogues leaking across the boundary is what
        # makes a random split report a number that does not generalise.
        smiles, labels = self._data()
        split = scaffold_split(smiles, labels)
        train_scaffolds = {scaffold_of(smiles[i]) for i in split.train}
        test_scaffolds = {scaffold_of(smiles[i]) for i in split.test}
        assert train_scaffolds.isdisjoint(test_scaffolds)

    def test_grouped_random_split_also_keeps_scaffolds_whole(self) -> None:
        smiles, labels = self._data()
        split = grouped_random_split(smiles, labels, seed=3)
        train_scaffolds = {scaffold_of(smiles[i]) for i in split.train}
        test_scaffolds = {scaffold_of(smiles[i]) for i in split.test}
        assert train_scaffolds.isdisjoint(test_scaffolds)

    def test_every_molecule_lands_somewhere_exactly_once(self) -> None:
        smiles, labels = self._data()
        split = scaffold_split(smiles, labels)
        assert sorted([*split.train, *split.test]) == list(range(len(smiles)))

    def test_different_seeds_give_different_partitions(self) -> None:
        # Across a run of seeds, not between one arbitrary pair: any two seeds
        # may legitimately land on the same partition when the number of
        # scaffold groups is small.
        smiles, labels = self._data()
        partitions = {
            grouped_random_split(smiles, labels, seed=seed).test for seed in range(10)
        }
        assert len(partitions) > 1

    def test_the_same_seed_reproduces_the_partition(self) -> None:
        smiles, labels = self._data()
        a = grouped_random_split(smiles, labels, seed=7)
        b = grouped_random_split(smiles, labels, seed=7)
        assert a.test == b.test

    def test_a_mismatched_label_count_is_refused(self) -> None:
        with pytest.raises(ValueError, match="molecules but"):
            scaffold_split([ASPIRIN, CAFFEINE], np.array([1]))

    @pytest.mark.parametrize("fraction", [0.0, 1.0, -0.1, 1.5])
    def test_an_impossible_test_fraction_is_refused(self, fraction: float) -> None:
        smiles, labels = self._data()
        with pytest.raises(ValueError, match="test_fraction"):
            scaffold_split(smiles, labels, test_fraction=fraction)
