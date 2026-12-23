"""Builders for the throwaway project the tests check."""

from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path


def write_experiment(
    project: Path,
    name: str,
    payload: dict,
    *,
    fail: bool = False,
    writes: bool = True,
) -> str:
    """Create a script that writes ``payload`` to results/<name>.json.

    Returns the command as a TOML array literal. An array, not a string:
    sys.executable on Windows is full of backslashes, which a TOML basic
    string reads as escapes and shlex reads as quoting. The array form has
    neither problem and is what a real manifest should use for any path.
    """
    script = project / f"{name}.py"
    target = f"results/{name}.json"
    write_line = (
        f"pathlib.Path(__file__).parent.joinpath({target!r})"
        '.write_text(json.dumps(payload), encoding="utf-8")'
        if writes
        else "pass"
    )
    body = textwrap.dedent(f"""
        import json, pathlib, sys
        payload = {payload!r}
        {write_line}
        sys.exit({1 if fail else 0})
    """)
    script.write_text(body, encoding="utf-8")
    interpreter = Path(sys.executable).as_posix()
    return f'["{interpreter}", "{script.name}"]'


def manifest_for(
    project: Path,
    *,
    experiments: str = "",
    citations: str = "",
    settings: str = "",
) -> Path:
    path = project / "reprodiff.toml"
    path.write_text(f"[reprodiff]\n{settings}\n{experiments}\n{citations}\n", encoding="utf-8")
    return path


def committed(project: Path, name: str, payload: dict) -> Path:
    path = project / "results" / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path
