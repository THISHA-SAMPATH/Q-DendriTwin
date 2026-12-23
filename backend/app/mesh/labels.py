"""Connected-component labelling for a binary mask.

The serve environment carries NumPy and Pillow and nothing else (ADR-0002), so
`scipy.ndimage.label` is not available and the 120 MB it would cost to get it is
not worth one function. This is a scanline union-find over the set pixels only:
for a BUSI lesion that is a few tens of thousands of iterations, which costs
single-digit milliseconds.

Why components matter at all: a U-Net mask is not guaranteed to be one blob. It
routinely returns a main region plus speckle, and meshing the speckle produces a
cloud of chips that reads as anatomical texture when it is really segmentation
noise. The twin therefore reports how many regions were found and how many it
dropped, rather than quietly rendering whichever one happened to be first.
"""

from __future__ import annotations

import numpy as np


def _find(parent: list[int], node: int) -> int:
    root = node
    while parent[root] != root:
        root = parent[root]
    # Path compression, so the second pass over a long chain is not quadratic.
    while parent[node] != root:
        parent[node], node = root, parent[node]
    return root


def _union(parent: list[int], a: int, b: int) -> None:
    root_a, root_b = _find(parent, a), _find(parent, b)
    if root_a != root_b:
        parent[max(root_a, root_b)] = min(root_a, root_b)


def label(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """Label 4-connected components of a boolean mask.

    Returns the label image (0 is background, components are 1..n) and n.

    4-connectivity rather than 8 is deliberate: two regions touching only at a
    corner are one pixel away from being separate, and calling them one region
    overstates how connected the segmentation actually is.
    """
    if mask.ndim != 2:
        msg = f"expected a 2D mask, got shape {mask.shape}"
        raise ValueError(msg)

    height, width = mask.shape
    labels = np.zeros((height, width), dtype=np.int32)
    parent: list[int] = [0]

    rows, cols = np.nonzero(mask)
    for row, col in zip(rows.tolist(), cols.tolist(), strict=True):
        up = labels[row - 1, col] if row > 0 else 0
        left = labels[row, col - 1] if col > 0 else 0

        if up and left:
            labels[row, col] = min(up, left)
            if up != left:
                _union(parent, up, left)
        elif up or left:
            labels[row, col] = up or left
        else:
            parent.append(len(parent))
            labels[row, col] = len(parent) - 1

    # Second pass: resolve every provisional label to its root, then renumber
    # the survivors so the caller gets a dense 1..n range.
    resolved = np.array([_find(parent, i) for i in range(len(parent))], dtype=np.int32)
    labels = resolved[labels]

    roots = np.unique(labels)
    roots = roots[roots != 0]
    renumber = np.zeros(int(labels.max()) + 1, dtype=np.int32)
    renumber[roots] = np.arange(1, len(roots) + 1, dtype=np.int32)

    return renumber[labels], len(roots)


def components(mask: np.ndarray, min_area_px: int = 1) -> list[np.ndarray]:
    """Boolean masks for each component of at least `min_area_px`, largest first."""
    labels, count = label(mask)
    if count == 0:
        return []

    areas = np.bincount(labels.ravel(), minlength=count + 1)
    order = sorted(range(1, count + 1), key=lambda i: -int(areas[i]))
    return [labels == i for i in order if areas[i] >= min_area_px]
