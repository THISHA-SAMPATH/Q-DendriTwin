"""Mask to twin geometry, under a fixed triangle budget.

The budget is not a nicety. The machine this targets renders on Intel HD 4600
(ADR-0001), so the frontend caps the scene at `Settings.max_triangles` and the
backend is what has to honour it. The simplification tolerance is therefore not
a constant: it is raised until the mesh fits, and the value that worked is
reported to the client in pixels. A viewer that shows a surface 4 px away from
the segmentation it came from should be able to say so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.mesh.labels import components, interior_holes
from app.mesh.outline import counter_clockwise, simplify, trace
from app.mesh.solid import Solid, ear_clip, extrude

#: Pixel value above which a mask pixel counts as lesion. The segmenter writes a
#: hard 0/255 mask, so anything in between is resampling at the edges.
THRESHOLD = 127

#: Regions smaller than this are not meshed. A handful of pixels is speckle, and
#: a chip of geometry floating beside the lesion reads as a satellite finding.
#: Their count and total area are reported rather than discarded silently.
MIN_REGION_PX = 25

#: At most this many regions are rendered, largest first.
MAX_REGIONS = 8

#: Slab thickness as a multiple of the region's equivalent diameter
#: (2*sqrt(area/pi)). A drawing choice with no measurement behind it: see the
#: module docstring of `app.mesh.solid`.
THICKNESS_FACTOR = 0.5

#: Where simplification starts, in pixels, before the budget loop raises it.
BASE_TOLERANCE_PX = 0.5

#: Each attempt multiplies the tolerance by this much.
TOLERANCE_GROWTH = 1.6

MAX_ATTEMPTS = 14

#: Hard cap on outline vertices per region, independent of the triangle budget.
#: Ear clipping is quadratic, so an outline of a few thousand vertices would
#: take seconds of CPU to triangulate even though the result would fit the
#: budget. At 0.5 px tolerance a BUSI lesion traces to roughly 250-300 vertices,
#: so this binds only on pathological masks.
MAX_RING_VERTICES = 320


@dataclass(frozen=True, slots=True)
class Region:
    """One meshed region of the mask."""

    area_px: int
    solid: Solid
    curvature_mean: float
    curvature_p95: float


@dataclass(frozen=True, slots=True)
class Twin:
    """Everything the twin endpoint needs to answer, geometry included."""

    regions: list[Region]
    width: int
    height: int
    mask_area_px: int
    regions_found: int
    regions_dropped: int
    dropped_area_px: int
    #: Enclosed background inside the rendered regions. The surface fills these
    #: in (ADR-0058), so they are counted to be disclosed, not drawn.
    holes_found: int
    holes_area_px: int
    tolerance_px: float
    thickness_px: float
    attempts: int
    #: Pixels per world unit. Positions are divided by this, so the frame's
    #: longer side spans exactly 1.0 and the viewer can scale a ruler.
    scale_px_per_unit: float

    @property
    def triangles(self) -> int:
        return sum(region.solid.triangle_count for region in self.regions)

    @property
    def vertices(self) -> int:
        return sum(region.solid.vertex_count for region in self.regions)

    @property
    def curvature_reference(self) -> float:
        """The 95th-percentile curvature across rendered regions, for the colour scale.

        The maximum would do the job badly: one spike from a single-pixel notch
        in the mask would compress every real variation into the bottom of the
        ramp.
        """
        if not self.regions:
            return 0.0
        return max(region.curvature_p95 for region in self.regions)


def load_mask(path: Path) -> np.ndarray:
    """Read a mask PNG as a boolean array."""
    from PIL import Image

    with Image.open(path) as handle:
        grey = handle.convert("L")
        return np.asarray(grey) > THRESHOLD


def _normalise(solid: Solid, width: int, height: int, scale: float) -> Solid:
    """Move a solid from (row, col, z) pixels into centred world units, y up.

    Image rows increase downwards and the y axis of a 3D scene increases
    upwards, so the row axis is negated. Skipping this is the classic bug that
    renders every lesion mirrored, and it is invisible on a roughly symmetric
    one.
    """
    rows, cols, depth = solid.positions.T
    positions = np.column_stack(
        [
            (cols - width / 2.0) / scale,
            (height / 2.0 - rows) / scale,
            depth / scale,
        ]
    ).astype(np.float32)

    row_n, col_n, depth_n = solid.normals.T
    normals = np.column_stack([col_n, -row_n, depth_n]).astype(np.float32)

    return Solid(
        positions=positions,
        normals=normals,
        indices=solid.indices,
        curvature=solid.curvature,
    )


def _rings_at(
    regions: list[np.ndarray],
    tolerance: float,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Trace and simplify each region, returning (region mask, outline) pairs.

    Split out from triangulation because it is cheap and triangulation is not.
    The triangle count of an extruded ring of n vertices is exactly 4n - 4 --
    two caps of n - 2 triangles and n quad walls -- so the budget can be checked
    from the outlines alone and the clipper runs once, on outlines known to fit.
    """
    rings: list[tuple[np.ndarray, np.ndarray]] = []
    for region_mask in regions:
        contour = trace(region_mask)
        if len(contour) < 3:
            continue

        ring = simplify(contour, tolerance)
        local = tolerance
        # The vertex cap is enforced here rather than by truncating the ring:
        # dropping vertices from a traced outline would leave a gap, where
        # re-simplifying keeps it closed.
        while len(ring) > MAX_RING_VERTICES and local < 1e4:
            local *= TOLERANCE_GROWTH
            ring = simplify(contour, local)

        ring = counter_clockwise(ring)
        if len(ring) >= 3:
            rings.append((region_mask, ring))
    return rings


def _predicted_triangles(rings: list[tuple[np.ndarray, np.ndarray]]) -> int:
    """Triangles an extruded slab needs for each outline: two caps plus the walls."""
    return sum(4 * len(ring) - 4 for _, ring in rings)


def _solidify(
    rings: list[tuple[np.ndarray, np.ndarray]],
    width: int,
    height: int,
    scale: float,
) -> list[Region]:
    built: list[Region] = []
    for region_mask, ring in rings:
        area_px = int(region_mask.sum())
        thickness = THICKNESS_FACTOR * 2.0 * math.sqrt(area_px / math.pi)
        solid = extrude(ring, ear_clip(ring), thickness)

        built.append(
            Region(
                area_px=area_px,
                solid=_normalise(solid, width, height, scale),
                curvature_mean=float(np.mean(solid.curvature)),
                curvature_p95=float(np.percentile(solid.curvature, 95)),
            )
        )
    return built


def build_twin(mask_path: Path, max_triangles: int) -> Twin:
    """Mesh a mask, raising the simplification tolerance until it fits the budget."""
    mask = load_mask(mask_path)
    height, width = mask.shape
    scale = float(max(width, height))

    found = components(mask, min_area_px=1)
    kept = [region for region in found if int(region.sum()) >= MIN_REGION_PX][:MAX_REGIONS]
    # What was dropped is reported by area, not by identity: `region in kept`
    # compares arrays elementwise and would raise.
    kept_area = sum(int(region.sum()) for region in kept)
    mask_area = int(mask.sum())

    # Counted on the regions actually rendered: a hole inside a region that was
    # dropped for being too small is not something the surface misrepresents.
    hole_counts = [interior_holes(region) for region in kept]
    holes_found = sum(count for count, _ in hole_counts)
    holes_area = sum(area for _, area in hole_counts)

    tolerance = BASE_TOLERANCE_PX
    rings: list[tuple[np.ndarray, np.ndarray]] = []
    attempts = 0

    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempts = attempt
        rings = _rings_at(kept, tolerance)
        if _predicted_triangles(rings) <= max_triangles:
            break
        tolerance *= TOLERANCE_GROWTH

    built = _solidify(rings, width, height, scale)

    return Twin(
        regions=built,
        width=width,
        height=height,
        mask_area_px=mask_area,
        regions_found=len(found),
        regions_dropped=len(found) - len(kept),
        dropped_area_px=mask_area - kept_area,
        holes_found=holes_found,
        holes_area_px=holes_area,
        tolerance_px=tolerance,
        thickness_px=(
            THICKNESS_FACTOR * 2.0 * math.sqrt(max(kept_area, 1) / math.pi) if kept else 0.0
        ),
        attempts=attempts,
        scale_px_per_unit=scale,
    )
