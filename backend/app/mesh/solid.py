"""Polygon to solid: ear clipping, extrusion, flat normals and boundary curvature.

The extrusion is the dishonest-looking part of this module, so it is worth being
exact about what it is. A B-mode frame is one plane through the tissue. It fixes
the lesion's extent in two directions and says nothing whatever about the third.
The slab's thickness is therefore a *drawing choice* and is labelled
ILLUSTRATIVE everywhere it surfaces; it is set from the in-plane size only so
that the result looks like a body rather than like a postage stamp, and that is
the entire justification.

The curvature field is different in kind. It is computed from the traced outline
and nothing else, so it is DERIVED: the turning angle at each vertex is a real
property of the segmentation's boundary, and margin irregularity is one of the
features the dendritic rules are actually written over.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class Solid:
    """A triangle soup with flat normals and one scalar per vertex."""

    #: (V, 3) float32 vertex positions.
    positions: np.ndarray
    #: (V, 3) float32 unit normals, one per vertex (vertices are not shared
    #: across faces of different orientation, so shading stays crisp).
    normals: np.ndarray
    #: (T, 3) int32 triangle indices.
    indices: np.ndarray
    #: (V,) float32 boundary curvature in radians per pixel, carried onto the
    #: vertices that came from each outline vertex. Cap interiors inherit the
    #: value of the outline vertex they belong to.
    curvature: np.ndarray

    @property
    def triangle_count(self) -> int:
        return int(self.indices.shape[0])

    @property
    def vertex_count(self) -> int:
        return int(self.positions.shape[0])


def _is_inside(point: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> bool:
    """Whether `point` lies strictly inside triangle abc (barycentric sign test)."""
    v0, v1, v2 = c - a, b - a, point - a
    dot00 = float(v0 @ v0)
    dot01 = float(v0 @ v1)
    dot02 = float(v0 @ v2)
    dot11 = float(v1 @ v1)
    dot12 = float(v1 @ v2)
    denominator = dot00 * dot11 - dot01 * dot01
    if abs(denominator) < 1e-12:
        return False
    u = (dot11 * dot02 - dot01 * dot12) / denominator
    v = (dot00 * dot12 - dot01 * dot02) / denominator
    return u > 1e-9 and v > 1e-9 and u + v < 1.0 - 1e-9


def _reflex_vertices(ring: np.ndarray, remaining: list[int]) -> list[int]:
    """Indices in `remaining` that turn clockwise, i.e. into the polygon."""
    reflex: list[int] = []
    for position, index in enumerate(remaining):
        a = ring[remaining[position - 1]]
        b = ring[index]
        c = ring[remaining[(position + 1) % len(remaining)]]
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0:
            reflex.append(index)
    return reflex


def ear_clip(ring: np.ndarray) -> np.ndarray:
    """Triangulate a simple counter-clockwise polygon. Returns (T, 3) indices.

    The fallback matters more than the happy path. Ear clipping assumes a simple
    polygon, and a traced-then-simplified outline is *almost* always simple --
    but a tolerance large enough to pull two lobes of a lesion together can make
    it self-intersecting. Rather than loop forever looking for an ear that does
    not exist, the clipper cuts the sharpest remaining corner and carries on. The
    result is a slightly wrong triangulation of a shape that was already wrong,
    which is better than a request that never returns.
    """
    count = len(ring)
    if count < 3:
        return np.empty((0, 3), dtype=np.int32)

    remaining = list(range(count))
    triangles: list[tuple[int, int, int]] = []

    while len(remaining) > 3:
        cut = -1
        # Only a reflex vertex can sit inside a candidate ear, so the
        # containment test runs against those alone. On a traced outline they
        # are a third of the ring or fewer, and the test is the inner loop of an
        # O(n^2) algorithm, so this is the difference between tens and hundreds
        # of milliseconds per region.
        reflex = _reflex_vertices(ring, remaining)

        for position in range(len(remaining)):
            previous = remaining[position - 1]
            current = remaining[position]
            following = remaining[(position + 1) % len(remaining)]

            a, b, c = ring[previous], ring[current], ring[following]
            cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cross <= 0:
                continue  # Reflex or degenerate: not an ear.

            corners = (previous, current, following)
            others = (index for index in reflex if index not in corners)
            if any(_is_inside(ring[index], a, b, c) for index in others):
                continue

            triangles.append((previous, current, following))
            cut = position
            break

        if cut < 0:
            # No ear found: the polygon is not simple. Cut the sharpest corner.
            angles = []
            for position in range(len(remaining)):
                a = ring[remaining[position - 1]]
                b = ring[remaining[position]]
                c = ring[remaining[(position + 1) % len(remaining)]]
                first, second = a - b, c - b
                scale = float(np.hypot(*first) * np.hypot(*second)) or 1.0
                angles.append(float(first @ second) / scale)
            cut = int(np.argmax(angles))
            triangles.append(
                (
                    remaining[cut - 1],
                    remaining[cut],
                    remaining[(cut + 1) % len(remaining)],
                )
            )

        remaining.pop(cut)

    triangles.append((remaining[0], remaining[1], remaining[2]))
    return np.asarray(triangles, dtype=np.int32)


def curvature_per_vertex(ring: np.ndarray) -> np.ndarray:
    """Discrete boundary curvature in radians per pixel, one value per vertex.

    The turning angle alone would not do: simplification leaves vertices
    unevenly spaced, so a gentle bend described by two distant vertices and a
    sharp spike described by two close ones can share a turning angle. Dividing
    by the mean adjacent edge length gives a quantity that does not depend on
    how finely the outline happens to be sampled.
    """
    count = len(ring)
    if count < 3:
        return np.zeros(count, dtype=np.float32)

    previous = np.roll(ring, 1, axis=0)
    following = np.roll(ring, -1, axis=0)
    incoming, outgoing = ring - previous, following - ring

    cross = incoming[:, 0] * outgoing[:, 1] - incoming[:, 1] * outgoing[:, 0]
    dot = np.sum(incoming * outgoing, axis=1)
    turn = np.abs(np.arctan2(cross, dot))

    span = 0.5 * (np.hypot(*incoming.T) + np.hypot(*outgoing.T))
    return (turn / np.maximum(span, 1e-6)).astype(np.float32)


def extrude(ring: np.ndarray, triangles: np.ndarray, thickness: float) -> Solid:
    """Extrude a 2D ring into a slab of the given thickness, centred on z = 0.

    Vertices are emitted three times over -- top cap, bottom cap, walls -- so
    that every triangle carries the normal of its own face. Sharing them would
    average a cap normal with a wall normal and round off the silhouette of what
    is, truthfully, a slab.
    """
    count = len(ring)
    half = thickness / 2.0
    edge_curvature = curvature_per_vertex(ring)

    flat = np.column_stack([ring[:, 0], ring[:, 1]])
    top = np.column_stack([flat, np.full(count, half)])
    bottom = np.column_stack([flat, np.full(count, -half)])

    positions = [top, bottom]
    normals = [
        np.tile(np.array([0.0, 0.0, 1.0]), (count, 1)),
        np.tile(np.array([0.0, 0.0, -1.0]), (count, 1)),
    ]

    # The caps take one uniform value, the region's mean, and the walls carry
    # the per-vertex figure.
    #
    # Curvature is a property of the *boundary*. Giving the cap vertices their
    # own boundary values makes the renderer interpolate between whichever three
    # of them the ear clipper happened to join, which paints a radial fan across
    # the top face -- a picture of the triangulation presented as if it were a
    # measurement of the tissue. The walls are the margin itself, so that is
    # where the varying colour belongs.
    cap = np.full(count, float(np.mean(edge_curvature)), dtype=np.float32)
    curvature = [cap, cap]

    # Caps. The bottom is the top's winding reversed, so both face outwards.
    indices = [triangles, triangles[:, ::-1] + count]

    wall_positions: list[np.ndarray] = []
    wall_normals: list[np.ndarray] = []
    wall_curvature: list[np.ndarray] = []
    wall_indices: list[tuple[int, int, int]] = []
    base = 2 * count

    for index in range(count):
        following = (index + 1) % count
        edge = ring[following] - ring[index]
        length = float(np.hypot(*edge)) or 1.0
        # Outward normal of a counter-clockwise ring: the edge rotated -90°.
        outward = np.array([edge[1] / length, -edge[0] / length, 0.0])

        start = base + 4 * index
        wall_positions.append(
            np.array(
                [
                    [ring[index][0], ring[index][1], -half],
                    [ring[following][0], ring[following][1], -half],
                    [ring[following][0], ring[following][1], half],
                    [ring[index][0], ring[index][1], half],
                ]
            )
        )
        wall_normals.append(np.tile(outward, (4, 1)))
        wall_curvature.append(
            np.array(
                [
                    edge_curvature[index],
                    edge_curvature[following],
                    edge_curvature[following],
                    edge_curvature[index],
                ]
            )
        )
        wall_indices.append((start, start + 1, start + 2))
        wall_indices.append((start, start + 2, start + 3))

    if wall_positions:
        positions.append(np.vstack(wall_positions))
        normals.append(np.vstack(wall_normals))
        curvature.append(np.concatenate(wall_curvature))
        indices.append(np.asarray(wall_indices, dtype=np.int32))

    return Solid(
        positions=np.vstack(positions).astype(np.float32),
        normals=np.vstack(normals).astype(np.float32),
        indices=np.vstack(indices).astype(np.int32),
        curvature=np.concatenate(curvature).astype(np.float32),
    )
