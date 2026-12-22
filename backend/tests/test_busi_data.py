"""Tests for BUSI loading, perceptual hashing and leak-free splitting.

The hashing and splitting tests build synthetic images, so they run without the
dataset. Tests that need the real download skip when it is absent, which keeps
the suite green on a fresh clone.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from modules.dendritic.data import (
    BUSI_EXPECTED_COUNTS,
    DuplicateReport,
    ScanRecord,
    _dct_matrix,
    group_near_duplicates,
    grouped_stratified_split,
    hamming,
    load_busi,
    load_image,
    load_mask,
    perceptual_hash,
    verify_no_group_leaks,
)

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
busi_only = pytest.mark.skipif(not BUSI_ROOT.exists(), reason="BUSI not downloaded")


def _blob(size=128, cx=64, cy=64, radius=20, seed=0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    image = 0.4 + 0.05 * rng.standard_normal((size, size))
    image[(xx - cx) ** 2 + (yy - cy) ** 2 < radius**2] = 0.15
    return np.clip(image, 0, 1)


# -- the DCT -------------------------------------------------------------------


def test_dct_matrix_is_orthonormal():
    """If the basis is not orthonormal the hash is not a DCT hash."""
    basis = _dct_matrix(32)
    identity = basis @ basis.T
    assert np.allclose(identity, np.eye(32), atol=1e-12)


def test_dct_matches_scipy_when_available():
    scipy_fft = pytest.importorskip("scipy.fft")
    signal = np.random.default_rng(0).standard_normal(16)
    assert np.allclose(_dct_matrix(16) @ signal, scipy_fft.dct(signal, norm="ortho"))


# -- the hash ------------------------------------------------------------------


def test_identical_images_hash_identically():
    image = _blob()
    assert perceptual_hash(image) == perceptual_hash(image.copy())


def test_hash_is_64_bits():
    assert 0 <= perceptual_hash(_blob()) < 2**64


def test_hash_survives_rescaling():
    """A resized copy is the commonest form of BUSI duplicate."""
    from PIL import Image

    image = _blob(size=256, cx=128, cy=128, radius=40)
    pil = Image.fromarray((image * 255).astype(np.uint8))
    smaller = np.asarray(pil.resize((128, 128), Image.Resampling.BILINEAR)) / 255.0
    assert hamming(perceptual_hash(image), perceptual_hash(smaller)) <= 6


def test_hash_survives_brightness_shift():
    image = _blob()
    brighter = np.clip(image + 0.08, 0, 1)
    assert hamming(perceptual_hash(image), perceptual_hash(brighter)) <= 6


def test_hash_separates_different_images():
    a = perceptual_hash(_blob(cx=40, cy=40, radius=12, seed=1))
    b = perceptual_hash(_blob(cx=90, cy=90, radius=30, seed=2))
    assert hamming(a, b) > 6


def test_hamming_counts_differing_bits():
    assert hamming(0b1011, 0b1000) == 2
    assert hamming(5, 5) == 0


# -- grouping ------------------------------------------------------------------


def test_duplicates_land_in_one_group():
    image = _blob()
    hashes = [perceptual_hash(image)] * 3 + [perceptual_hash(_blob(cx=20, cy=100, radius=8))]
    groups, report = group_near_duplicates(hashes, ["benign"] * 4)
    assert groups[0] == groups[1] == groups[2]
    assert groups[3] != groups[0]
    assert report.n_groups == 2
    assert report.largest_group == 3


def test_transitive_near_duplicates_merge():
    """A~B and B~C must put A and C together even if A and C are far apart."""
    a = 0b0
    b = 0b111
    c = 0b111111
    assert hamming(a, c) > 5
    groups, report = group_near_duplicates([a, b, c], ["x"] * 3, threshold=5)
    assert len(set(groups)) == 1
    assert report.n_groups == 1


def test_cross_class_groups_are_reported():
    """The same image under two labels means the label is unreliable; this must
    surface rather than be silently merged."""
    image = _blob()
    hashes = [perceptual_hash(image), perceptual_hash(image)]
    _, report = group_near_duplicates(hashes, ["benign", "malignant"])
    assert report.cross_class_groups == [("benign", "malignant")]


def test_distinct_images_are_not_merged():
    hashes = [
        perceptual_hash(_blob(cx=20 + 25 * i, cy=30 + 20 * i, radius=8 + 4 * i, seed=i))
        for i in range(6)
    ]
    groups, report = group_near_duplicates(hashes, ["benign"] * 6)
    assert report.n_groups == 6
    assert len(set(groups)) == 6


# -- splitting -----------------------------------------------------------------


def test_split_never_separates_a_group():
    groups = [i // 3 for i in range(60)]
    labels = ["benign" if i % 2 else "malignant" for i in range(60)]
    splits = grouped_stratified_split(groups, labels, seed=1)
    verify_no_group_leaks(groups, splits)  # raises on a leak


def test_split_covers_every_record_exactly_once():
    groups = list(range(50))
    labels = ["benign"] * 50
    splits = grouped_stratified_split(groups, labels)
    flat = sorted(i for s in splits for i in s)
    assert flat == list(range(50))


def test_split_preserves_class_balance():
    groups = list(range(300))
    labels = ["benign"] * 200 + ["malignant"] * 100
    train, validation, test = grouped_stratified_split(groups, labels, seed=3)
    for indices in (train, validation, test):
        share = sum(1 for i in indices if labels[i] == "benign") / len(indices)
        assert 0.60 <= share <= 0.73, f"benign share drifted to {share:.3f}"


def test_split_is_reproducible():
    groups = list(range(90))
    labels = ["benign"] * 90
    assert grouped_stratified_split(groups, labels, seed=7) == grouped_stratified_split(
        groups, labels, seed=7
    )


def test_different_seeds_give_different_splits():
    groups = list(range(90))
    labels = ["benign"] * 90
    assert grouped_stratified_split(groups, labels, seed=1) != grouped_stratified_split(
        groups, labels, seed=2
    )


def test_fractions_must_sum_to_one():
    with pytest.raises(ValueError, match=r"sum to 1\.0"):
        grouped_stratified_split([0, 1], ["a", "b"], fractions=(0.5, 0.3, 0.3))


def test_leak_verifier_actually_catches_a_leak():
    """The guard is only worth having if it fails on a real leak."""
    groups = [0, 0, 1, 1]
    with pytest.raises(AssertionError, match="leak"):
        verify_no_group_leaks(groups, ([0], [1], [2, 3]))


# -- loading -------------------------------------------------------------------


def test_missing_root_raises():
    with pytest.raises(FileNotFoundError, match="BUSI not found"):
        load_busi(Path("nowhere-at-all"))


def test_record_knows_whether_it_has_a_lesion():
    normal = ScanRecord("normal (1)", Path("a.png"), (), "normal")
    benign = ScanRecord("benign (1)", Path("b.png"), (Path("b_mask.png"),), "benign")
    assert not normal.is_lesion
    assert benign.is_lesion
    assert benign.malignant == 0
    assert ScanRecord("m", Path("m.png"), (), "malignant").malignant == 1


def test_duplicate_report_defaults_to_no_cross_class_groups():
    report = DuplicateReport(10, 10, 0, 0, 1)
    assert report.cross_class_groups == []


@busi_only
def test_busi_has_the_published_composition():
    """Guards against a truncated download or a pruned mirror. Several mirrors
    in circulation are subsets -- one common one has 629 images, not 780."""
    records = load_busi(BUSI_ROOT)
    counts = {c: sum(1 for r in records if r.label_class == c) for c in BUSI_EXPECTED_COUNTS}
    assert counts == BUSI_EXPECTED_COUNTS
    assert len(records) == 780


@busi_only
def test_every_busi_case_has_at_least_one_mask():
    assert all(r.mask_paths for r in load_busi(BUSI_ROOT))


@busi_only
def test_multi_region_cases_are_found():
    """Glob cannot be used on these stems: "benign (100)" contains parentheses,
    which glob reads as pattern syntax. An earlier version silently found none."""
    records = load_busi(BUSI_ROOT)
    assert sum(1 for r in records if len(r.mask_paths) > 1) == 17


@busi_only
def test_multi_region_masks_are_unioned_not_truncated():
    records = {r.stem: r for r in load_busi(BUSI_ROOT)}
    record = records["benign (195)"]
    assert len(record.mask_paths) == 3
    shape = load_image(record.image_path).shape
    combined = load_mask(record, shape)
    first = load_mask(
        ScanRecord(record.stem, record.image_path, record.mask_paths[:1], record.label_class),
        shape,
    )
    assert combined.sum() > first.sum()


@busi_only
def test_normal_scans_have_empty_masks():
    records = [r for r in load_busi(BUSI_ROOT) if r.label_class == "normal"][:10]
    for record in records:
        shape = load_image(record.image_path).shape
        assert load_mask(record, shape).sum() == 0
