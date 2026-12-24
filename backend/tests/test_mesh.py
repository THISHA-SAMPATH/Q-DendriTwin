"""Mask-to-mesh reconstruction (Module 4).

Geometry fails quietly. A mirrored lesion, an inside-out slab or a triangulation
that misses a corner all render as something, and all of them look plausible on
a dark background. So these tests check invariants rather than output: the
signed volume against area x thickness, the triangle areas against the polygon
area, the stored normals against the winding, and the tolerance against the
boundary it claims to approximate.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from app.mesh import build_twin
from app.mesh.labels import components, interior_holes, label
from app.mesh.outline import counter_clockwise, signed_area, simplify, trace
from app.mesh.solid import curvature_per_vertex, ear_clip, extrude

BUSI = Path("D:/qdt/datasets/busi_raw")


def _disc(size: int = 64, radius: float = 20.0) -> np.ndarray:
    rows, cols = np.mgrid[0:size, 0:size]
    centre = (size - 1) / 2.0
    return (rows - centre) ** 2 + (cols - centre) ** 2 <= radius**2


def _rectangle(height: int = 20, width: int = 30, pad: int = 5) -> np.ndarray:
    mask = np.zeros((height + 2 * pad, width + 2 * pad), dtype=bool)
    mask[pad : pad + height, pad : pad + width] = True
    return mask


def _triangle_areas(ring: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    corners = ring[triangles]
    first = corners[:, 1] - corners[:, 0]
    second = corners[:, 2] - corners[:, 0]
    return 0.5 * np.abs(first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0])


def _signed_volume(solid) -> float:
    """Volume by the divergence theorem. Negative means the surface is inside out."""
    corners = solid.positions[solid.indices]
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    return float(np.sum(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0)


def _normals_agree(solid) -> float:
    """Share of triangles whose stored normal points the same way as its winding."""
    corners = solid.positions[solid.indices]
    geometric = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    lengths = np.linalg.norm(geometric, axis=1)
    # Degenerate slivers have no meaningful normal; they shade as nothing either way.
    usable = lengths > 1e-9
    geometric = geometric[usable] / lengths[usable, None]
    stored = solid.normals[solid.indices[usable, 0]]
    return float(np.mean(np.einsum("ij,ij->i", geometric, stored) > 0.5))


class TestRegionsAreCountedNotAssumed:
    def test_an_empty_mask_has_no_components(self) -> None:
        assert components(np.zeros((16, 16), dtype=bool)) == []

    def test_two_separated_blobs_are_two_components(self) -> None:
        mask = np.zeros((16, 16), dtype=bool)
        mask[2:5, 2:5] = True
        mask[10:14, 10:14] = True
        assert len(components(mask)) == 2

    def test_components_come_back_largest_first(self) -> None:
        mask = np.zeros((16, 16), dtype=bool)
        mask[1:3, 1:3] = True  # 4 px
        mask[8:13, 8:13] = True  # 25 px
        found = components(mask)
        assert [int(region.sum()) for region in found] == [25, 4]

    def test_a_diagonal_touch_is_two_regions(self) -> None:
        """4-connectivity, deliberately. Two regions meeting at a corner are one
        pixel from being separate, and calling them one overstates the
        segmentation's connectedness."""
        mask = np.zeros((8, 8), dtype=bool)
        mask[1:3, 1:3] = True
        mask[3:5, 3:5] = True
        assert len(components(mask)) == 2

    def test_a_u_shape_is_one_component(self) -> None:
        """Union-find's reason for existing: the arms are labelled separately on
        the first scanline pass and only merge at the base."""
        mask = np.zeros((10, 10), dtype=bool)
        mask[2:9, 2:4] = True
        mask[2:9, 6:8] = True
        mask[7:9, 2:8] = True
        _, count = label(mask)
        assert count == 1

    def test_the_size_floor_excludes_small_regions(self) -> None:
        mask = np.zeros((20, 20), dtype=bool)
        mask[2:12, 2:12] = True  # 100 px
        mask[17, 17] = True  # 1 px
        assert len(components(mask, min_area_px=25)) == 1


class TestTheOutlineFollowsTheMask:
    def test_a_rectangle_traces_its_own_perimeter(self) -> None:
        mask = _rectangle(height=20, width=30)
        contour = trace(components(mask)[0])
        # Boundary pixels of a 20x30 block: the full border, corners once each.
        assert len(contour) == 2 * 20 + 2 * 30 - 4

    def test_the_ring_does_not_repeat_its_first_point(self) -> None:
        """A closed ring that lists its start twice has a zero-length edge, which
        the ear clipper cannot cut and the shoelace formula counts as a vertex."""
        contour = trace(components(_rectangle())[0])
        assert not np.array_equal(contour[0], contour[-1])

    def test_every_traced_point_is_a_mask_pixel(self) -> None:
        region = components(_disc())[0]
        contour = trace(region)
        assert all(region[row, col] for row, col in contour)

    def test_an_isolated_pixel_traces_to_one_point(self) -> None:
        mask = np.zeros((8, 8), dtype=bool)
        mask[4, 4] = True
        assert len(trace(mask)) == 1

    def test_an_isthmus_is_traversed_rather_than_cutting_the_ring_short(self) -> None:
        """Jacob's stopping criterion. Two blocks joined by a one-pixel-wide
        bridge pass through the same pixel twice; stopping at "back at the
        start" would return only the first lobe."""
        mask = np.zeros((9, 20), dtype=bool)
        mask[2:7, 1:7] = True
        mask[4, 7:13] = True
        mask[2:7, 13:19] = True
        contour = trace(components(mask)[0])
        # Both lobes have to appear, which they cannot if the walk stopped early.
        assert contour[:, 1].min() <= 1
        assert contour[:, 1].max() >= 18

    def test_simplification_stays_within_its_stated_tolerance(self) -> None:
        """The tolerance is served to the client as the largest distance between
        the rendered surface and the mask boundary, so it has to be true."""
        region = components(_disc(size=96, radius=34))[0]
        contour = trace(region).astype(np.float64)
        tolerance = 2.0
        ring = simplify(contour, tolerance)

        closed = np.vstack([ring, ring[:1]])
        starts, ends = closed[:-1], closed[1:]
        edges = ends - starts
        lengths = np.maximum(np.hypot(*edges.T), 1e-12)

        # Distance from each traced point to the nearest simplified edge.
        offsets = contour[:, None, :] - starts[None, :, :]
        along = np.clip(np.einsum("pij,ij->pi", offsets, edges) / lengths**2, 0.0, 1.0)
        nearest = starts[None, :, :] + along[:, :, None] * edges[None, :, :]
        distance = np.min(np.linalg.norm(contour[:, None, :] - nearest, axis=2), axis=1)

        assert distance.max() <= tolerance + 1e-6

    def test_a_straight_edge_collapses_to_its_endpoints(self) -> None:
        ring = simplify(trace(components(_rectangle())[0]), 1.0)
        assert len(ring) == 4  # A rectangle needs exactly four corners.

    def test_rings_are_wound_counter_clockwise_for_the_clipper(self) -> None:
        ring = counter_clockwise(simplify(trace(components(_disc())[0]), 1.0))
        assert signed_area(ring) > 0


class TestTriangulationCoversThePolygon:
    def test_a_convex_ring_yields_n_minus_two_triangles(self) -> None:
        ring = counter_clockwise(simplify(trace(components(_disc())[0]), 1.0))
        assert len(ear_clip(ring)) == len(ring) - 2

    def test_the_triangles_sum_to_the_polygon_area(self) -> None:
        """The invariant that catches a missed ear: a triangulation that skips
        part of the polygon still returns triangles, and they still render."""
        ring = counter_clockwise(simplify(trace(components(_disc(96, 34))[0]), 1.5))
        total = float(_triangle_areas(ring, ear_clip(ring)).sum())
        assert total == pytest.approx(abs(signed_area(ring)) / 2.0, rel=1e-6)

    def test_a_non_convex_ring_is_triangulated_correctly(self) -> None:
        mask = np.zeros((24, 24), dtype=bool)
        mask[4:20, 4:10] = True
        mask[14:20, 4:20] = True  # an L
        ring = counter_clockwise(simplify(trace(components(mask)[0]), 0.5))
        triangles = ear_clip(ring)
        assert len(triangles) == len(ring) - 2
        total = float(_triangle_areas(ring, triangles).sum())
        assert total == pytest.approx(abs(signed_area(ring)) / 2.0, rel=1e-6)

    def test_no_triangle_is_degenerate(self) -> None:
        ring = counter_clockwise(simplify(trace(components(_disc(96, 34))[0]), 1.0))
        assert float(_triangle_areas(ring, ear_clip(ring)).min()) > 0.0


class TestTheSlabIsASlab:
    def _slab(self, thickness: float = 6.0):
        ring = counter_clockwise(simplify(trace(components(_disc(96, 34))[0]), 1.0))
        return ring, extrude(ring, ear_clip(ring), thickness)

    def test_triangle_count_is_two_caps_plus_the_walls(self) -> None:
        ring, solid = self._slab()
        assert solid.triangle_count == 4 * len(ring) - 4

    def test_the_volume_is_the_cross_section_times_the_thickness(self) -> None:
        ring, solid = self._slab(thickness=6.0)
        area = abs(signed_area(ring)) / 2.0
        assert _signed_volume(solid) == pytest.approx(area * 6.0, rel=1e-6)

    def test_the_surface_is_not_inside_out(self) -> None:
        """A negative volume means every normal points into the solid, which
        renders as a lesion lit from inside and is easy to miss."""
        _, solid = self._slab()
        assert _signed_volume(solid) > 0

    def test_stored_normals_agree_with_the_winding(self) -> None:
        _, solid = self._slab()
        assert _normals_agree(solid) == 1.0

    def test_the_slab_is_centred_on_z_nought(self) -> None:
        _, solid = self._slab(thickness=6.0)
        depth = solid.positions[:, 2]
        assert depth.min() == pytest.approx(-3.0)
        assert depth.max() == pytest.approx(3.0)

    def test_the_caps_are_one_colour_so_the_triangulation_does_not_show(self) -> None:
        """A cap is flat and its interior has no boundary. Carrying per-vertex
        boundary curvature onto cap vertices makes the renderer interpolate
        across the ear clipper's fan, drawing the triangulation as if it were
        data. The caps therefore take the region's mean, uniformly."""
        ring, solid = self._slab()
        caps = solid.curvature[: 2 * len(ring)]
        assert float(caps.max() - caps.min()) == pytest.approx(0.0, abs=1e-6)

    def test_the_walls_still_vary_with_the_margin(self) -> None:
        """The fix must not flatten the signal, only move it to where the
        boundary actually is."""
        ring, solid = self._slab()
        walls = solid.curvature[2 * len(ring) :]
        assert float(walls.max() - walls.min()) > 0.0

    def test_every_index_refers_to_a_vertex(self) -> None:
        _, solid = self._slab()
        assert int(solid.indices.max()) < solid.vertex_count
        assert int(solid.indices.min()) >= 0
        assert len(solid.curvature) == solid.vertex_count


class TestCurvatureDescribesTheOutline:
    def test_a_straight_edge_has_no_curvature(self) -> None:
        ring = np.array([[0.0, 0.0], [0.0, 10.0], [5.0, 10.0], [5.0, 0.0]])
        # The two vertices in the middle of each side are corners; sample a
        # genuinely straight run instead.
        straight = np.array([[0.0, 0.0], [0.0, 5.0], [0.0, 10.0], [5.0, 10.0], [5.0, 0.0]])
        assert curvature_per_vertex(straight)[1] == pytest.approx(0.0, abs=1e-6)
        assert curvature_per_vertex(ring).max() > 0.0

    def test_a_circle_has_curvature_near_one_over_its_radius(self) -> None:
        radius = 40.0
        angles = np.linspace(0.0, 2.0 * math.pi, 64, endpoint=False)
        ring = np.column_stack([radius * np.cos(angles), radius * np.sin(angles)])
        values = curvature_per_vertex(ring)
        assert float(np.mean(values)) == pytest.approx(1.0 / radius, rel=0.05)

    def test_curvature_does_not_depend_on_how_finely_the_circle_is_sampled(self) -> None:
        """The reason it is divided by edge length: simplification leaves
        vertices unevenly spaced, and a turning angle alone would make a coarse
        outline look sharper than a fine one of the same shape."""
        radius = 40.0
        coarse = np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False)
        fine = np.linspace(0.0, 2.0 * math.pi, 96, endpoint=False)
        ring_of = lambda a: np.column_stack([radius * np.cos(a), radius * np.sin(a)])  # noqa: E731
        assert float(np.mean(curvature_per_vertex(ring_of(coarse)))) == pytest.approx(
            float(np.mean(curvature_per_vertex(ring_of(fine)))), rel=0.05
        )


class TestBuildingATwinFromAMask:
    def _mask_file(self, tmp_path: Path, mask: np.ndarray) -> Path:
        from PIL import Image

        path = tmp_path / "mask.png"
        Image.fromarray((mask * 255).astype(np.uint8), mode="L").save(path)
        return path

    def test_an_empty_mask_builds_nothing(self, tmp_path: Path) -> None:
        twin = build_twin(self._mask_file(tmp_path, np.zeros((32, 32), bool)), 8_000)
        assert twin.regions == []
        assert twin.triangles == 0
        assert twin.regions_found == 0

    def test_speckle_is_dropped_and_reported(self, tmp_path: Path) -> None:
        mask = np.zeros((64, 64), dtype=bool)
        mask[10:40, 10:40] = True
        mask[60, 60] = True  # one stray pixel
        twin = build_twin(self._mask_file(tmp_path, mask), 8_000)
        assert len(twin.regions) == 1
        assert twin.regions_found == 2
        assert twin.regions_dropped == 1
        assert twin.dropped_area_px == 1

    def test_the_triangle_budget_is_honoured(self, tmp_path: Path) -> None:
        twin = build_twin(self._mask_file(tmp_path, _disc(256, 100)), 200)
        assert twin.triangles <= 200
        assert twin.attempts > 1  # it had to coarsen to get there

    def test_coarsening_is_reported_in_the_tolerance(self, tmp_path: Path) -> None:
        from app.mesh.build import BASE_TOLERANCE_PX

        twin = build_twin(self._mask_file(tmp_path, _disc(256, 100)), 200)
        assert twin.tolerance_px > BASE_TOLERANCE_PX

    def test_the_lesion_is_not_rendered_upside_down(self, tmp_path: Path) -> None:
        """Image rows increase downwards, scene y increases upwards. Getting this
        wrong mirrors every result and is invisible on a symmetric lesion."""
        mask = np.zeros((64, 64), dtype=bool)
        mask[4:20, 24:40] = True  # near the top of the frame
        twin = build_twin(self._mask_file(tmp_path, mask), 8_000)
        assert float(twin.regions[0].solid.positions[:, 1].min()) > 0.0

    def test_geometry_stays_inside_the_frame_in_world_units(self, tmp_path: Path) -> None:
        twin = build_twin(self._mask_file(tmp_path, _disc(64, 28)), 8_000)
        positions = twin.regions[0].solid.positions
        assert float(np.abs(positions[:, 0]).max()) <= 0.5 + 1e-6
        assert float(np.abs(positions[:, 1]).max()) <= 0.5 + 1e-6

    def test_thickness_follows_the_stated_rule(self, tmp_path: Path) -> None:
        from app.mesh.build import THICKNESS_FACTOR

        mask = _disc(64, 20)
        twin = build_twin(self._mask_file(tmp_path, mask), 8_000)
        area = int(mask.sum())
        expected = THICKNESS_FACTOR * 2.0 * math.sqrt(area / math.pi)
        assert twin.thickness_px == pytest.approx(expected, rel=1e-6)


@pytest.mark.skipif(not BUSI.is_dir(), reason="BUSI dataset not present")
class TestAgainstRealMasks:
    """The synthetic shapes above are convex and clean. Real masks are neither."""

    def _masks(self, kind: str, count: int = 5) -> list[Path]:
        return sorted((BUSI / kind).glob("*_mask.png"))[:count]

    @pytest.mark.parametrize("kind", ["benign", "malignant"])
    def test_real_lesions_produce_a_solid_of_the_right_volume(self, kind: str) -> None:
        for path in self._masks(kind):
            twin = build_twin(path, 8_000)
            assert twin.regions, f"{path.name} produced no geometry"
            for region in twin.regions:
                volume = _signed_volume(region.solid)
                unit = twin.scale_px_per_unit
                expected = (region.area_px / unit**2) * (twin.thickness_px / unit)
                # Simplification shaves the boundary, so the slab is slightly
                # smaller than the mask it came from; it must not be larger.
                assert 0.85 <= volume / expected <= 1.02, path.name

    @pytest.mark.parametrize("kind", ["benign", "malignant"])
    def test_real_lesions_render_the_right_way_out(self, kind: str) -> None:
        for path in self._masks(kind):
            for region in build_twin(path, 8_000).regions:
                assert _normals_agree(region.solid) > 0.98, path.name

    def test_a_normal_scan_mask_builds_nothing(self) -> None:
        """BUSI normal scans ship an all-black mask: there is no lesion to mesh."""
        for path in self._masks("normal", count=3):
            assert build_twin(path, 8_000).regions == []

    def test_every_real_mask_fits_the_budget(self) -> None:
        for kind in ("benign", "malignant"):
            for path in self._masks(kind, count=8):
                assert build_twin(path, 8_000).triangles <= 8_000, path.name


class TestAHoleIsCountedBecauseItIsNotRendered:
    """A lesion with an anechoic centre is drawn solid, and must say so.

    The tracer follows outer contours and the clipper triangulates them as
    simple polygons, so enclosed background disappears into the surface. These
    tests pin the disclosure, not a fix: if hole-aware triangulation is ever
    written, `holes_found` stays meaningful and the note changes.
    """

    def _mask_file(self, tmp_path: Path, mask: np.ndarray) -> Path:
        from PIL import Image

        path = tmp_path / "mask.png"
        Image.fromarray((mask * 255).astype(np.uint8), mode="L").save(path)
        return path

    def _ring(self, size: int = 64, outer: float = 24.0, inner: float = 12.0) -> np.ndarray:
        yy, xx = np.mgrid[0:size, 0:size]
        r = np.sqrt((yy - size / 2) ** 2 + (xx - size / 2) ** 2)
        return (r < outer) & (r > inner)

    def test_a_ring_reports_one_hole(self) -> None:
        count, area = interior_holes(self._ring())
        assert count == 1
        assert area > 0

    def test_a_solid_disc_reports_none(self) -> None:
        assert interior_holes(_disc()) == (0, 0)

    def test_an_empty_region_reports_none(self) -> None:
        assert interior_holes(np.zeros((16, 16), dtype=bool)) == (0, 0)

    def test_background_touching_the_frame_edge_is_not_a_hole(self) -> None:
        #: A C-shape opens onto the background. The gap is not enclosed, so
        #: counting it would over-report the caveat on an ordinary mask.
        mask = self._ring()
        mask[30:34, 32:] = False
        assert interior_holes(mask)[0] == 0

    def test_two_holes_are_counted_separately(self) -> None:
        mask = np.zeros((64, 64), dtype=bool)
        mask[8:56, 8:56] = True
        mask[16:22, 16:22] = False
        mask[40:46, 40:46] = False
        count, area = interior_holes(mask)
        assert count == 2
        assert area == 72

    def test_the_twin_carries_the_hole_count(self, tmp_path: Path) -> None:
        twin = build_twin(self._mask_file(tmp_path, self._ring()), 8_000)
        assert twin.holes_found == 1
        assert twin.holes_area_px > 0

    def test_a_solid_lesion_carries_a_zero_rather_than_nothing(self, tmp_path: Path) -> None:
        twin = build_twin(self._mask_file(tmp_path, _disc()), 8_000)
        assert twin.holes_found == 0
        assert twin.holes_area_px == 0

    def test_the_rendered_surface_really_does_fill_the_hole(self, tmp_path: Path) -> None:
        """The reason the disclosure exists, asserted rather than assumed.

        If this ever fails because the geometry got hole-aware, that is good
        news: fix the note, keep the count.
        """
        ring = self._ring()
        twin = build_twin(self._mask_file(tmp_path, ring), 8_000)
        assert twin.regions, "the ring should mesh to something"
        #: Volume of a slab over the annulus would be area_annulus * thickness.
        #: Filled, it is area_disc * thickness -- strictly larger.
        scale = twin.scale_px_per_unit
        thickness = twin.thickness_px / scale
        volume = sum(_signed_volume(region.solid) for region in twin.regions)
        annulus = float(ring.sum()) / (scale**2) * thickness
        #: Every other mask in this file satisfies 0.85 <= volume/area <= 1.02.
        #: A ring breaks that invariant upward, which is the defect itself.
        assert volume > annulus * 1.2, (
            "the surface no longer overstates a ring; update holes_note"
        )

    def test_holes_inside_a_dropped_region_are_not_counted(self, tmp_path: Path) -> None:
        #: A region below the size floor is not rendered, so its hole is not
        #: something the surface misrepresents.
        mask = _disc()
        #: 5x5 block less its centre: 24 px, one below MIN_REGION_PX, holding
        #: exactly one enclosed pixel. Placed in a corner the disc never meets.
        mask[2:7, 2:7] = True
        mask[4, 4] = False
        twin = build_twin(self._mask_file(tmp_path, mask), 8_000)
        assert twin.regions_dropped == 1, "the speck should fall below the floor"
        assert twin.holes_found == 0
