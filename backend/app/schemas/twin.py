"""Response shapes for Module 4 — the 3D bio-digital twin.

This module's integrity problem is the opposite of Module 1's. There the risk
was a number meaning more than it should; here it is a *picture* meaning more
than it should. A shaded three-dimensional object on a dark background looks
like a scan of a body. It is not one. It is one 2D segmentation mask, extruded.

Three things are therefore stated in the payload rather than left to the UI:

1. **The third dimension is invented.** `thickness` is ILLUSTRATIVE and
   `thickness_rule` spells out the arithmetic that produced it. A B-mode frame
   constrains two dimensions and says nothing about the third.
2. **The surface is not the mask.** `tolerance` is the largest distance, in
   pixels, between the rendered surface and the traced boundary it came from.
3. **No stiffness field exists.** The blueprint asks for a biomechanical
   overlay. B-mode ultrasound carries no elastography, so there is nothing to
   compute one from, and generating a plausible-looking one would be fabricated
   data under CLAUDE.md section 4. `stiffness` records that refusal in the
   response rather than in a document nobody opens. What the mesh *is* coloured
   by -- boundary curvature -- is DERIVED from the real outline.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import Quantity

#: What the reconstruction concluded, as a closed set rather than free text.
OUTCOMES = ("reconstructed", "no_geometry")


class FrameData(BaseModel):
    """The pixel grid the mask came from, so a viewer can place the lesion in it."""

    width: Quantity
    height: Quantity
    scale_px_per_unit: Quantity = Field(
        description=(
            "Pixels per world unit. Positions are divided by this, so the frame's "
            "longer side spans exactly 1.0 and a viewer can draw a scale bar."
        )
    )


class GeometryData(BaseModel):
    """What was built, and how far it is from the mask."""

    triangles: Quantity
    vertices: Quantity
    tolerance: Quantity = Field(
        description=(
            "Simplification tolerance actually used. No vertex of the rendered "
            "surface lies further than this from the traced mask boundary."
        )
    )
    thickness: Quantity = Field(
        description="Extrusion depth. A drawing choice, not a measurement."
    )
    thickness_rule: str
    build_ms: Quantity
    budget_attempts: Quantity = Field(
        description=(
            "How many tolerances were tried before the mesh fitted the triangle "
            "budget. More than one means the surface was coarsened to fit."
        )
    )


class RegionsData(BaseModel):
    """How many separate pieces the mask was in.

    A U-Net mask is not guaranteed to be one blob, and rendering only the
    largest piece without saying so would present a fragmented segmentation as a
    single clean finding.
    """

    found: Quantity
    rendered: Quantity
    dropped: Quantity
    rendered_area: Quantity = Field(
        description="Mask area, in pixels, that was actually meshed."
    )
    dropped_area: Quantity = Field(
        description="Mask area, in pixels, that was found but not rendered."
    )
    frame_coverage: Quantity = Field(
        description=(
            "Share of the scan frame the rendered geometry occupies. The camera "
            "zooms to fill the viewport with the lesion, so a region covering "
            "0.5% of a frame and one covering 30% look alike on screen; this is "
            "the figure that tells them apart."
        )
    )
    min_region_px: Quantity
    holes_found: Quantity = Field(
        description=(
            "Enclosed background inside the rendered regions -- an anechoic "
            "centre, as a cyst segments. The reconstruction traces outer "
            "contours only and fills these in, so the surface shows solid "
            "tissue where the mask says there is none (ADR-0058). Reported "
            "because solid against cystic is a primary discriminator in breast "
            "ultrasound reporting, which makes filling one a misrepresentation "
            "rather than a simplification."
        )
    )
    holes_area: Quantity = Field(
        description=(
            "Total area, in pixels, of that enclosed background. The share of "
            "the rendered area this represents is how wrong the solid surface "
            "is for this lesion."
        )
    )
    holes_note: str = Field(
        description=(
            "Plain statement of what the surface does with holes, carried in "
            "the response rather than left in a document, for the same reason "
            "the stiffness sentence is (ADR-0029)."
        )
    )


class CurvatureData(BaseModel):
    """The scalar the surface is coloured by: boundary curvature, in radians per pixel.

    Derived from the traced outline alone. Margin irregularity is a real feature
    of the segmentation and one the dendritic rules are written over, which is
    why this stands in for the stiffness field that cannot honestly be produced.

    It varies across the *sides* of the slab only. The flat faces take the
    region's mean: a face has no boundary, so interpolating boundary values
    across one draws the triangulation's fan rather than anything about the
    lesion.
    """

    mean: Quantity
    reference: Quantity = Field(
        description=(
            "Upper end of the colour ramp: the 95th percentile across rendered "
            "regions. The maximum would let one single-pixel notch flatten the scale."
        )
    )


class TwinData(BaseModel):
    outcome: str
    frame: FrameData
    geometry: GeometryData | None
    regions: RegionsData
    curvature: CurvatureData | None
    mesh_url: str | None = Field(
        default=None,
        description="Where the vertex buffers can be fetched. Null when nothing was built.",
    )
    source_run_id: str = Field(
        description="The diagnostics run whose mask this was reconstructed from."
    )
    stiffness: str = Field(
        description="Why no biomechanical overlay is served. Not a placeholder."
    )
    note: str
