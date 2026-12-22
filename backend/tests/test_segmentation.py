"""Tests for the segmentation metrics and the U-Net.

Dice and IoU are pure NumPy and run everywhere. HD95 needs scipy and the model
needs torch; both live only in the training environment (ADR-0002), so those
tests skip in the API environment rather than failing it.
"""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.segmentation import (
    INPUT_SIZE,
    UNetConfig,
    _surface_coordinates,
    dice,
    false_positive_fraction,
    hausdorff_95,
    iou,
)


def _disc(size=64, cx=32, cy=32, radius=10):
    yy, xx = np.mgrid[0:size, 0:size]
    return (xx - cx) ** 2 + (yy - cy) ** 2 < radius**2


# -- Dice ----------------------------------------------------------------------


def test_dice_is_one_on_a_perfect_match():
    mask = _disc()
    assert dice(mask, mask) == pytest.approx(1.0)


def test_dice_is_zero_when_disjoint():
    assert dice(_disc(cx=15, cy=15), _disc(cx=50, cy=50)) == 0.0


def test_dice_on_half_overlap():
    """Two 100-pixel masks sharing 50 pixels: 2*50/(100+100) = 0.5."""
    a = np.zeros((20, 20), dtype=bool)
    b = np.zeros((20, 20), dtype=bool)
    a[0:10, 0:10] = True
    b[5:15, 0:10] = True
    assert dice(a, b) == pytest.approx(0.5)


def test_dice_is_one_when_both_masks_are_empty():
    """A correct prediction of 'no lesion here' is not a failure."""
    empty = np.zeros((16, 16), dtype=bool)
    assert dice(empty, empty) == 1.0


def test_dice_is_zero_when_exactly_one_mask_is_empty():
    empty = np.zeros((16, 16), dtype=bool)
    assert dice(_disc(16, 8, 8, 4), empty) == 0.0
    assert dice(empty, _disc(16, 8, 8, 4)) == 0.0


def test_dice_is_symmetric():
    a, b = _disc(cx=28), _disc(cx=34)
    assert dice(a, b) == pytest.approx(dice(b, a))


# -- IoU -----------------------------------------------------------------------


def test_iou_is_one_on_a_perfect_match():
    mask = _disc()
    assert iou(mask, mask) == pytest.approx(1.0)


def test_iou_relates_to_dice():
    """IoU = Dice / (2 - Dice) holds for every pair; a mismatch means one of the
    two is wrong."""
    a, b = _disc(cx=28, radius=12), _disc(cx=36, radius=9)
    d = dice(a, b)
    assert iou(a, b) == pytest.approx(d / (2 - d))


def test_iou_is_one_on_two_empty_masks():
    empty = np.zeros((16, 16), dtype=bool)
    assert iou(empty, empty) == 1.0


def test_iou_never_exceeds_dice():
    rng = np.random.default_rng(0)
    for _ in range(20):
        a = rng.random((24, 24)) > 0.5
        b = rng.random((24, 24)) > 0.5
        assert iou(a, b) <= dice(a, b) + 1e-12


# -- surfaces and HD95 -----------------------------------------------------------


def test_surface_excludes_interior_pixels():
    square = np.zeros((20, 20), dtype=bool)
    square[5:15, 5:15] = True
    surface = _surface_coordinates(square)
    assert len(surface) == 36  # a 10x10 square has a 36-pixel border
    assert not any((6 <= y <= 13) and (6 <= x <= 13) for y, x in surface)


def test_surface_of_a_single_pixel_is_that_pixel():
    mask = np.zeros((8, 8), dtype=bool)
    mask[3, 4] = True
    assert _surface_coordinates(mask).tolist() == [[3, 4]]


def test_surface_treats_the_image_edge_as_boundary():
    """A mask touching the frame must still have a surface there, or distances
    to it are measured from the wrong place."""
    mask = np.zeros((8, 8), dtype=bool)
    mask[0:3, 0:3] = True
    surface = _surface_coordinates(mask)
    assert [0, 0] in surface.tolist()


def test_hd95_is_zero_on_a_perfect_match():
    pytest.importorskip("scipy")
    mask = _disc()
    assert hausdorff_95(mask, mask) == pytest.approx(0.0)


def test_hd95_is_nan_when_a_mask_is_empty():
    """Substituting the image diagonal would turn a completely missed lesion
    into a finite number that averages away."""
    pytest.importorskip("scipy")
    empty = np.zeros((16, 16), dtype=bool)
    assert np.isnan(hausdorff_95(_disc(16, 8, 8, 4), empty))
    assert np.isnan(hausdorff_95(empty, _disc(16, 8, 8, 4)))
    assert np.isnan(hausdorff_95(empty, empty))


def test_hd95_grows_with_displacement():
    pytest.importorskip("scipy")
    target = _disc(cx=32)
    near = hausdorff_95(_disc(cx=34), target)
    far = hausdorff_95(_disc(cx=44), target)
    assert 0 < near < far


def test_hd95_of_concentric_discs_is_about_the_radius_difference():
    pytest.importorskip("scipy")
    distance = hausdorff_95(_disc(radius=10), _disc(radius=16))
    assert 5.0 <= distance <= 7.0, distance


def test_hd95_is_symmetric():
    pytest.importorskip("scipy")
    a, b = _disc(cx=28, radius=13), _disc(cx=37, radius=8)
    assert hausdorff_95(a, b) == pytest.approx(hausdorff_95(b, a))


# -- false positive area -----------------------------------------------------------


def test_false_positive_fraction_is_the_predicted_share():
    mask = np.zeros((10, 10), dtype=bool)
    mask[0:2, 0:5] = True
    assert false_positive_fraction(mask) == pytest.approx(0.10)


def test_false_positive_fraction_is_zero_on_a_clean_prediction():
    assert false_positive_fraction(np.zeros((10, 10), dtype=bool)) == 0.0


# -- the network ---------------------------------------------------------------


def test_unet_preserves_spatial_size():
    pytest.importorskip("torch")
    import torch

    from modules.dendritic.segmentation import build_unet

    model = build_unet()
    model.eval()
    with torch.no_grad():
        out = model(torch.zeros(2, 1, INPUT_SIZE, INPUT_SIZE))
    assert tuple(out.shape) == (2, 1, INPUT_SIZE, INPUT_SIZE)


def test_unet_stays_within_its_parameter_budget():
    """The hardware (ADR-0001) is the constraint, so the size is a tested
    property, not an incidental one."""
    pytest.importorskip("torch")

    from modules.dendritic.segmentation import build_unet, count_parameters

    assert count_parameters(build_unet()) < 200_000


def test_unet_outputs_logits_not_probabilities():
    """A sigmoid inside the model plus BCEWithLogits outside is a silent
    double-sigmoid; this pins the contract."""
    pytest.importorskip("torch")
    import torch

    from modules.dendritic.segmentation import build_unet

    model = build_unet()
    with torch.no_grad():
        out = model(torch.randn(4, 1, 32, 32) * 5)
    assert out.min() < 0.0 or out.max() > 1.0


def test_unet_width_is_configurable():
    pytest.importorskip("torch")

    from modules.dendritic.segmentation import build_unet, count_parameters

    small = count_parameters(build_unet(UNetConfig(base_width=4)))
    large = count_parameters(build_unet(UNetConfig(base_width=8)))
    assert small < large
