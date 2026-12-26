"""Guards on the one surface that accepts bytes from a stranger.

`/api/diagnostics/analyse` is the only endpoint on the deployed API that takes
a file. Everything here is a property that an audit checked by hand once and
that nothing else would notice breaking.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

from app.config import REPO_ROOT
from app.uploads import ACCEPTED

BACKEND = REPO_ROOT / "backend"


def _names_imagemath(node: ast.AST) -> bool:
    """Whether this node imports or reaches for `ImageMath`."""
    if isinstance(node, ast.Import):
        return any(a.name.split(".")[-1] == "ImageMath" for a in node.names)
    if isinstance(node, ast.ImportFrom):
        return any(a.name == "ImageMath" for a in node.names)
    return isinstance(node, ast.Attribute) and node.attr == "ImageMath"


def test_imagemath_is_not_used_anywhere() -> None:
    """CVE-2026-137940, unfixed upstream as of 2026-12-26.

    `ImageMath`'s integer divide and modulo guard against a zero divisor but
    not against INT32_MIN / -1, which raises a hardware divide exception. A
    mode-`I` image carrying INT32_MIN is obtainable from a crafted TIFF, and
    `ACCEPTED` takes TIFF, so the delivery vector is open by design.

    What keeps it unreachable is that no code here imports `ImageMath`. That is
    a property of the codebase, not of Pillow, so it is asserted rather than
    assumed -- otherwise a future convenience import re-opens it silently.
    """
    hits = []
    for path in BACKEND.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover - not our file to fix
            continue
        # Parsed, not grepped: a comment naming ImageMath (there is one, in
        # app/uploads.py) is documentation, while an import is the hazard.
        for node in ast.walk(tree):
            if _names_imagemath(node):
                hits.append(path)
    assert not hits, (
        "ImageMath is reachable again: "
        + ", ".join(str(p.relative_to(REPO_ROOT)) for p in hits)
        + ". Either drop TIFF from ACCEPTED or clamp the divisor; see "
        "app/uploads.py."
    )


def test_the_format_allowlist_stays_small() -> None:
    """Pillow opens far more than this. Each addition is a new decoder."""
    assert set(ACCEPTED) == {"PNG", "JPEG", "BMP", "TIFF"}


@pytest.mark.parametrize("fmt", sorted(ACCEPTED))
def test_every_accepted_format_maps_to_a_safe_extension(fmt: str) -> None:
    """The stored name takes its extension from here, never from the client."""
    suffix = ACCEPTED[fmt]
    assert suffix.startswith(".")
    assert suffix == suffix.lower()
    assert "/" not in suffix and "\\" not in suffix and ".." not in suffix


def test_the_client_filename_is_never_used_to_build_a_path() -> None:
    """The stored name is generated; a filename of `../../x.png` must not matter."""
    source = (BACKEND / "app" / "uploads.py").read_text(encoding="utf-8")
    assert "uuid.uuid4().hex" in source, "the stored name is no longer generated"
    assert ".filename" not in source, (
        "uploads.py now reads the client's filename; it must not reach a path"
    )


def test_orjson_is_not_a_dependency() -> None:
    """Removed after an audit: unused, and carrying four advisories.

    Asserted so that a later `pip freeze > requirements.txt` cannot quietly
    bring it back along with whatever it had.
    """
    pins = (BACKEND / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "orjson" not in pins


def test_no_tracked_file_holds_a_dotenv() -> None:
    """A committed .env is the usual way a secret escapes."""
    listing = subprocess.run(
        ["git", "ls-files"],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if listing.returncode != 0:
        pytest.skip("not a git checkout")
    offenders = [
        name
        for name in listing.stdout.splitlines()
        if Path(name).name == ".env" or Path(name).name.startswith(".env.")
        if Path(name).name != ".env.example"
    ]
    assert not offenders, f"tracked dotenv files: {offenders}"
