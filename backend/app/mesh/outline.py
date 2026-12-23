"""Turning a filled region into a polygon: boundary tracing, then simplification.

Two steps, kept apart because they fail differently. Tracing is exact -- it
returns every boundary pixel of the region, in order, and a bug there shows up
as a torn or self-crossing ring. Simplification is lossy by design, and its
tolerance is the single knob that decides whether the mesh fits the triangle
budget.

The tolerance is reported to the client in pixels, because it is the honest
answer to "how far can this surface be from the mask it came from": no vertex of
the simplified ring sits further than the tolerance from the traced boundary.
"""

from __future__ import annotations

import numpy as np

#: The 8-neighbourhood in clockwise order, starting due west, as (drow, dcol).
_CLOCKWISE: tuple[tuple[int, int], ...] = (
    (0, -1),
    (-1, -1),
    (-1, 0),
    (-1, 1),
    (0, 1),
    (1, 1),
    (1, 0),
    (1, -1),
)

#: Index into `_CLOCKWISE` of the direction from a pixel back to its west neighbour.
_WEST = 0


def trace(region: np.ndarray) -> np.ndarray:
    """Trace the outer boundary of one filled region, clockwise in image space.

    Moore-neighbour tracing with Jacob's stopping criterion: the walk ends when
    it re-enters a pixel it has already entered *from the same direction*.
    Stopping merely on "back at the start" is the classic bug -- a region with a
    one-pixel isthmus passes through its start pixel twice and the ring is cut
    short.

    Returns an (N, 2) array of (row, col) pixel centres. Holes are not traced:
    an extruded slab with a hole in it would have to claim the hole means
    something, and in a B-mode mask it usually means the segmenter was unsure.
    """
    filled = np.nonzero(region)
    if len(filled[0]) == 0:
        return np.empty((0, 2), dtype=np.int64)

    height, width = region.shape
    start = (int(filled[0][0]), int(filled[1][0]))

    def is_set(row: int, col: int) -> bool:
        return 0 <= row < height and 0 <= col < width and bool(region[row, col])

    contour: list[tuple[int, int]] = []
    seen: set[tuple[int, int, int]] = set()
    current, backtrack = start, _WEST

    # A boundary cannot be longer than the region's perimeter bound; the cap is
    # a guard against a malformed input looping forever, not a normal exit.
    for _ in range(8 * int(region.sum()) + 8):
        state = (current[0], current[1], backtrack)
        if state in seen:
            break
        seen.add(state)
        contour.append(current)

        for step in range(1, 9):
            direction = (backtrack + step) % 8
            drow, dcol = _CLOCKWISE[direction]
            candidate = (current[0] + drow, current[1] + dcol)
            if is_set(*candidate):
                # Where we came from, as seen from the pixel we are entering.
                backtrack = (direction + 4) % 8
                current = candidate
                break
        else:
            break  # An isolated pixel has no neighbour to walk to.

    # Jacob's criterion re-enters the start pixel from a different direction
    # before it terminates, so the walk ends with the start repeated. Returning
    # it twice would give a ring with a zero-length edge, which `signed_area`
    # and the ear clipper both assume is not there.
    if len(contour) > 1 and contour[-1] == contour[0]:
        contour.pop()

    return np.asarray(contour, dtype=np.int64)


def _perpendicular_distance(
    points: np.ndarray, start: np.ndarray, end: np.ndarray
) -> np.ndarray:
    """Distance from each point to the segment start-end (to the point if degenerate)."""
    segment = end - start
    length = float(np.hypot(*segment))
    if length == 0.0:
        return np.hypot(*(points - start).T)
    # |cross product| / |segment| is the perpendicular distance to the infinite
    # line. For RDP that is the correct measure: the chain's endpoints are kept,
    # so no interior point projects outside the segment by more than it deviates.
    offset = points - start
    return np.abs(offset[:, 0] * segment[1] - offset[:, 1] * segment[0]) / length


def _rdp(chain: np.ndarray, tolerance: float) -> np.ndarray:
    """Ramer-Douglas-Peucker on an open chain, iteratively (no recursion limit)."""
    if len(chain) < 3:
        return chain

    keep = np.zeros(len(chain), dtype=bool)
    keep[0] = keep[-1] = True
    stack: list[tuple[int, int]] = [(0, len(chain) - 1)]

    while stack:
        first, last = stack.pop()
        if last <= first + 1:
            continue
        inner = chain[first + 1 : last]
        distances = _perpendicular_distance(inner, chain[first], chain[last])
        index = int(np.argmax(distances))
        if distances[index] > tolerance:
            split = first + 1 + index
            keep[split] = True
            stack.append((first, split))
            stack.append((split, last))

    return chain[keep]


def simplify(contour: np.ndarray, tolerance: float) -> np.ndarray:
    """Simplify a closed ring, returning (M, 2) vertices with no repeated last point.

    A closed ring has no endpoints to anchor RDP, so it is split at two
    well-separated vertices -- the one furthest from the centroid and the one
    furthest from that -- and each half is simplified as an open chain. Running
    RDP on the ring as if it were a chain from index 0 instead collapses
    whichever part of the outline happens to start the array.
    """
    if len(contour) < 4:
        return contour.astype(np.float64)

    points = contour.astype(np.float64)
    centroid = points.mean(axis=0)
    anchor = int(np.argmax(np.hypot(*(points - centroid).T)))
    rolled = np.roll(points, -anchor, axis=0)
    opposite = int(np.argmax(np.hypot(*(rolled - rolled[0]).T)))

    first = _rdp(rolled[: opposite + 1], tolerance)
    second = _rdp(rolled[opposite:], tolerance)
    ring = np.vstack([first[:-1], second[:-1]])

    return _drop_collinear(ring, tolerance)


def _drop_collinear(ring: np.ndarray, tolerance: float) -> np.ndarray:
    """Remove vertices that add no shape, and any that coincide with a neighbour.

    Ear clipping divides by triangle area, so a zero-area vertex is not a
    cosmetic problem: it is a degenerate ear that the clipper can neither cut
    nor skip.
    """
    if len(ring) < 4:
        return ring

    kept: list[np.ndarray] = []
    for index in range(len(ring)):
        previous = kept[-1] if kept else ring[index - 1]
        following = ring[(index + 1) % len(ring)]
        edge_a, edge_b = ring[index] - previous, following - ring[index]
        if np.hypot(*edge_a) < 1e-9:
            continue
        # Twice the triangle area; small means the three points are a straight
        # line, so the middle one carries no information about the outline.
        area = abs(edge_a[0] * edge_b[1] - edge_a[1] * edge_b[0])
        if area < max(tolerance, 1e-9) * 1e-3:
            continue
        kept.append(ring[index])

    return np.asarray(kept, dtype=np.float64) if len(kept) >= 3 else ring


def signed_area(ring: np.ndarray) -> float:
    """Twice the signed area of a closed ring, by the shoelace formula."""
    if len(ring) < 3:
        return 0.0
    following = np.roll(ring, -1, axis=0)
    return float(np.sum(ring[:, 0] * following[:, 1] - following[:, 0] * ring[:, 1]))


def counter_clockwise(ring: np.ndarray) -> np.ndarray:
    """The same ring, wound counter-clockwise, which is what the ear clipper assumes."""
    return ring if signed_area(ring) > 0 else ring[::-1].copy()
