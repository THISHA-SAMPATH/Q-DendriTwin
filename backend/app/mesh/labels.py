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


def interior_holes(region: np.ndarray) -> tuple[int, int]:
    """Count the enclosed holes in one region, and their total area in pixels.

    A hole is background fully enclosed by the region: an anechoic centre, as a
    cyst segments. The boundary tracer follows the *outer* contour only and the
    ear clipper triangulates it as a simple polygon, so a hole is filled in and
    the surface shows solid tissue where the mask says there is none. Solid
    against cystic is a primary discriminator in breast ultrasound reporting, so
    a twin that silently fills a cyst misrepresents the finding rather than
    merely simplifying it.

    Nothing here renders the hole. It is counted so the response can say the
    surface does not represent it (ADR-0058); claiming to show it would need
    triangulation of a polygon with holes, which this pipeline does not do.

    Implemented by labelling the *background* and discarding every component
    that touches the frame border: what is left is enclosed. The first version
    flood-filled inward from the border in a Python loop, which was correct and
    far too slow -- on a 500x500 mask it dominated the twin request. This
    reuses `label`, so it costs one more pass over an array already being
    labelled rather than a per-pixel interpreter loop.
    """
    if not region.any():
        return 0, 0

    # Only the region's own bounding box can contain a hole of it, so the rest
    # of the frame is labelled for nothing: on a 598x449 scan that was 31% of
    # the whole twin build. Cropped and padded with one ring of background --
    # which connects right around the crop, so "touches the border" still means
    # "reaches the outside" -- the same answer costs a tenth as much.
    rows = np.any(region, axis=1)
    cols = np.any(region, axis=0)
    y0, y1 = int(np.argmax(rows)), int(len(rows) - np.argmax(rows[::-1]))
    x0, x1 = int(np.argmax(cols)), int(len(cols) - np.argmax(cols[::-1]))
    cropped = region[y0:y1, x0:x1]

    padded = np.zeros((cropped.shape[0] + 2, cropped.shape[1] + 2), dtype=bool)
    padded[1:-1, 1:-1] = cropped

    background = ~padded
    labels, count = label(background)
    if count == 0:
        return 0, 0

    border = np.concatenate([labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]])
    outside = {int(v) for v in np.unique(border) if v > 0}

    enclosed_labels = [i for i in range(1, count + 1) if i not in outside]
    if not enclosed_labels:
        return 0, 0

    areas = np.bincount(labels.ravel(), minlength=count + 1)
    return len(enclosed_labels), int(sum(areas[i] for i in enclosed_labels))
