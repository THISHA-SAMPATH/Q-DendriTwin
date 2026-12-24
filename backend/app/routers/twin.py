"""Module 4 endpoints — mask to renderable pseudo-volume.

The twin is keyed on a **diagnostics run**, not on an upload of its own. That is
the integration the platform is for: Module 1 segments a frame and writes a mask
into the run directory, and Module 4 reconstructs from that exact artefact. A
twin that accepted its own upload would be a fifth demo rather than a stage in
one pipeline, and nothing would tie the geometry on screen to the verdict beside
it.

Two endpoints, deliberately split:

* `GET /twin/{run_id}` returns the labelled description -- counts, tolerance,
  what was dropped, what is not being claimed -- and nothing a GPU needs.
* `GET /twin/{run_id}/mesh` returns the vertex buffers.

The buffers are served without a `response_model` and so sit outside the
provenance contract. That is the point of ADR-0028 and not a loophole: a vertex
coordinate is not a quantity anybody reads, and the provenance of the geometry
*as a whole* is declared in the envelope above, where a reader will see it.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import numpy as np
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.session import get_session
from app.errors import NotFoundError
from app.mesh import Twin, build_twin
from app.mesh.build import MIN_REGION_PX, THICKNESS_FACTOR
from app.records import analysis_for_run, attach_mesh
from app.routers.diagnostics import MASK_NAME
from app.runs import create_run, is_run_id
from app.schemas.common import Envelope, Provenance, Quantity
from app.schemas.twin import (
    CurvatureData,
    FrameData,
    GeometryData,
    RegionsData,
    TwinData,
)

log = logging.getLogger(__name__)

#: Said in the response, not only in a document. The reconstruction traces
#: outer contours and triangulates them as simple polygons, so background
#: enclosed by a region is filled in (ADR-0058).
HOLES_NOTE = (
    "The surface is built from outer contours only, so any enclosed background "
    "inside a region -- an anechoic centre, as a cyst segments -- is filled in "
    "and shown as solid. Where holes_found is above zero, the geometry "
    "overstates how solid the lesion is by holes_area pixels of cross-section. "
    "Solid against cystic is a primary discriminator in breast ultrasound "
    "reporting, so read that figure before reading the shape."
)

router = APIRouter(prefix="/twin", tags=["twin"])

#: Cached geometry, written beside the mask it was built from.
MESH_NAME = "twin-mesh.json"

#: Decimal places kept when serialising the buffers. Positions are in units of
#: the frame's longer side, so five places resolve well under a pixel on any
#: frame this project handles, and the payload is a third of the size.
POSITION_DP = 5
NORMAL_DP = 4

THICKNESS_RULE = (
    f"{THICKNESS_FACTOR:g} x the region's equivalent diameter (2*sqrt(area/pi)), "
    "in pixels. This is a drawing choice and nothing more: a single B-mode frame "
    "fixes a lesion's extent in two dimensions and carries no information at all "
    "about the third."
)

STIFFNESS = (
    "None is served. The blueprint asks for a biomechanical overlay, and B-mode "
    "ultrasound carries no elastography, so there is no measurement from which "
    "to compute one. A plausible-looking stiffness field would be fabricated "
    "data (CLAUDE.md section 4). The surface is instead coloured by boundary "
    "curvature, which is derived from the traced outline of the real mask."
)

NOTE = (
    "Illustrative geometry, not anatomy. This is one 2D segmentation mask, "
    "extruded to a slab; it is not a volumetric reconstruction, not a measurement "
    "of a lesion's shape in three dimensions, and not clinically validated. The "
    "mask itself came from a segmenter whose held-out mean Dice is reported with "
    "the diagnostic result, so the outline this surface follows is itself "
    "approximate."
)

EMPTY_NOTE = (
    "No geometry was built. Either the segmenter localised nothing in this scan, "
    f"or every region it did find was smaller than {MIN_REGION_PX} px and was "
    "dropped as speckle. An empty twin is not evidence that the scan is normal: "
    "see the diagnostic result for what the models actually concluded."
)


def _derived(value: float, unit: str | None = None, note: str | None = None) -> Quantity:
    return Quantity(value=value, unit=unit, provenance=Provenance.DERIVED, note=note)


def _mask_for(run_id: str, settings: Settings) -> Path:
    """The mask PNG of a diagnostics run, or a 404 that does not leak the path."""
    if not is_run_id(run_id):
        msg = f"{run_id!r} is not a run id."
        raise NotFoundError(msg)

    candidate = (settings.runs_dir / run_id / MASK_NAME).resolve()
    root = settings.runs_dir.resolve()
    if not candidate.is_file() or root not in candidate.parents:
        msg = f"no mask recorded for run {run_id}."
        raise NotFoundError(msg)
    return candidate


def _rounded(values: np.ndarray, places: int) -> list[float]:
    return [round(value, places) for value in values.ravel().tolist()]


def _write_mesh(twin: Twin, path: Path) -> None:
    """Cache the buffers beside the mask, so the GPU fetch does not re-mesh."""
    payload = {
        "scale_px_per_unit": twin.scale_px_per_unit,
        "curvature_reference": round(twin.curvature_reference, POSITION_DP),
        "regions": [
            {
                "area_px": region.area_px,
                "positions": _rounded(region.solid.positions, POSITION_DP),
                "normals": _rounded(region.solid.normals, NORMAL_DP),
                "indices": region.solid.indices.ravel().tolist(),
                "curvature": _rounded(region.solid.curvature, POSITION_DP),
            }
            for region in twin.regions
        ],
    }
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


@router.get("/{run_id}", response_model=Envelope[TwinData])
def reconstruct(
    run_id: str,
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
) -> Envelope[TwinData]:
    """Reconstruct a pseudo-volume from the mask a diagnostics run produced."""
    mask_path = _mask_for(run_id, settings)
    run = create_run(session, settings, note=f"twin/reconstruct from {run_id}")

    started = time.perf_counter()
    twin = build_twin(mask_path, settings.max_triangles)
    build_ms = (time.perf_counter() - started) * 1000.0

    rendered_area = twin.mask_area_px - twin.dropped_area_px
    frame_px = float(twin.width * twin.height)

    regions = RegionsData(
        found=_derived(twin.regions_found, "regions"),
        rendered=_derived(len(twin.regions), "regions"),
        dropped=_derived(
            twin.regions_dropped,
            "regions",
            note="found in the mask but below the size floor, or past the render cap",
        ),
        rendered_area=_derived(rendered_area, "px"),
        dropped_area=_derived(twin.dropped_area_px, "px"),
        frame_coverage=_derived(
            rendered_area / frame_px if frame_px > 0 else 0.0,
            note=(
                "share of the frame this geometry occupies; the viewport zooms "
                "to fill, so size on screen is not scale"
            ),
        ),
        min_region_px=Quantity(
            value=MIN_REGION_PX,
            unit="px",
            provenance=Provenance.ILLUSTRATIVE,
            note="the size floor itself is a rendering choice, not a measurement",
        ),
        holes_found=_derived(
            twin.holes_found,
            note=(
                "enclosed background inside the rendered regions; the surface fills these in"
            ),
        ),
        holes_area=_derived(twin.holes_area_px, "px"),
        holes_note=HOLES_NOTE,
    )
    frame = FrameData(
        width=_derived(twin.width, "px"),
        height=_derived(twin.height, "px"),
        scale_px_per_unit=_derived(twin.scale_px_per_unit, "px/unit"),
    )

    if not twin.regions:
        log.info("no twin geometry", extra={"run_id": run.run_id, "source_run_id": run_id})
        return Envelope(
            data=TwinData(
                outcome="no_geometry",
                frame=frame,
                geometry=None,
                regions=regions,
                curvature=None,
                mesh_url=None,
                source_run_id=run_id,
                stiffness=STIFFNESS,
                note=f"{EMPTY_NOTE} {NOTE}",
            ),
            run=run,
        )

    mesh_path = mask_path.parent / MESH_NAME
    _write_mesh(twin, mesh_path)

    # The chain the session report walks. `analyses.mesh_path` has existed since
    # Milestone 2 and nothing ever set it, so until now no row in the database
    # connected a reconstruction to the scan it was built from. A twin built
    # before analyses were recorded at all has no row to attach to, which is
    # why this is conditional rather than an assertion.
    analysis = analysis_for_run(session, run_id)
    if analysis is not None:
        attach_mesh(session, analysis, mesh_path)

    return Envelope(
        data=TwinData(
            outcome="reconstructed",
            frame=frame,
            geometry=GeometryData(
                triangles=_derived(twin.triangles, "triangles"),
                vertices=_derived(twin.vertices, "vertices"),
                tolerance=_derived(
                    twin.tolerance_px,
                    "px",
                    note="largest distance between this surface and the traced mask boundary",
                ),
                thickness=Quantity(
                    value=twin.thickness_px,
                    unit="px",
                    provenance=Provenance.ILLUSTRATIVE,
                    note="invented depth; a B-mode frame measures nothing in this axis",
                ),
                thickness_rule=THICKNESS_RULE,
                build_ms=_derived(round(build_ms, 1), "ms"),
                budget_attempts=_derived(
                    twin.attempts,
                    note=(
                        "tolerances tried before the mesh fitted the "
                        f"{settings.max_triangles:,}-triangle budget"
                    ),
                ),
            ),
            regions=regions,
            curvature=CurvatureData(
                mean=_derived(
                    float(sum(r.curvature_mean for r in twin.regions) / len(twin.regions)),
                    "rad/px",
                    note="mean turning angle per pixel of outline, averaged over regions",
                ),
                reference=_derived(
                    twin.curvature_reference,
                    "rad/px",
                    note="upper end of the colour ramp: the 95th percentile",
                ),
            ),
            mesh_url=f"/api/twin/{run_id}/mesh",
            source_run_id=run_id,
            stiffness=STIFFNESS,
            note=NOTE,
        ),
        run=run,
    )


@router.get("/{run_id}/mesh")
def mesh(run_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    """The vertex buffers for a run's twin, built on first request and cached.

    No `response_model`: this is a buffer, not a result. See the module docstring
    and ADR-0028.
    """
    mask_path = _mask_for(run_id, settings)
    cached = mask_path.parent / MESH_NAME

    if not cached.is_file():
        twin = build_twin(mask_path, settings.max_triangles)
        if not twin.regions:
            msg = f"no geometry was built for run {run_id}."
            raise NotFoundError(msg)
        _write_mesh(twin, cached)

    return FileResponse(
        cached,
        media_type="application/json",
        headers={
            "X-Content-Type-Options": "nosniff",
            # The geometry is a pure function of a mask that never changes, so
            # it is safe to cache for as long as the run directory lives.
            "Cache-Control": "private, max-age=3600",
        },
    )
