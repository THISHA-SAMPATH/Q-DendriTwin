"""The frontend's provenance enum must match the backend's, value for value.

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
