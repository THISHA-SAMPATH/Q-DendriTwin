"""The frontend's closed enums must match the backend's, value for value.

These are two hand-maintained lists until the OpenAPI client is generated in a
later milestone. A mismatch would mean the interface silently mislabels data,
which is the one failure this project cannot afford.
"""

from __future__ import annotations

import re

import pytest

from app.config import REPO_ROOT
from app.schemas.common import Provenance

PROVENANCE_TS = REPO_ROOT / "frontend" / "src" / "types" / "provenance.ts"
REPORT_TS = REPO_ROOT / "frontend" / "src" / "features" / "report" / "schemas.ts"


@pytest.mark.skipif(not PROVENANCE_TS.exists(), reason="frontend not present")
def test_frontend_mirrors_the_backend_enum() -> None:
    source = PROVENANCE_TS.read_text(encoding="utf-8")
    match = re.search(r"PROVENANCE\s*=\s*\[(.*?)\]", source, re.DOTALL)
    assert match, f"could not find the PROVENANCE tuple in {PROVENANCE_TS}"

    frontend_values = re.findall(r"'([a-z]+)'", match.group(1))
    backend_values = [member.value for member in Provenance]

    assert frontend_values == backend_values, (
        "frontend/src/types/provenance.ts has drifted from app/schemas/common.py::Provenance"
    )


@pytest.mark.skipif(not REPORT_TS.exists(), reason="frontend not present")
def test_frontend_mirrors_the_link_states() -> None:
    """The same hazard as the provenance enum, in the report's own claims.

    `PipelineLink.status` says whether an arrow in the blueprint's diagram is
    real and whether it carried this scan. The frontend parses it as a closed
    set and styles each value; a value the backend emits and the frontend has
    no wording for would either fail at the boundary or, worse, render as the
    wrong claim. See ADR-0043.
    """
    import typing

    from app.schemas.session import PipelineLink

    source = REPORT_TS.read_text(encoding="utf-8")
    match = re.search(r"LINK_STATES\s*=\s*\[(.*?)\]", source, re.DOTALL)
    assert match, f"could not find the LINK_STATES tuple in {REPORT_TS}"

    frontend_values = re.findall(r"'([a-z_]+)'", match.group(1))
    backend_values = list(typing.get_args(PipelineLink.model_fields["status"].annotation))

    assert frontend_values == backend_values, (
        "frontend/src/features/report/schemas.ts has drifted from "
        "app/schemas/session.py::PipelineLink.status"
    )
