# Copyright 2026 Thisha Sampath
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Checking that a figure quoted in a document came from a result file.

This is the half that reproducibility tooling usually leaves out. Provenance
capture records what ran; re-running proves the code still executes; neither
shows that the number written in the README is the number the code produced.
A figure is typed into prose by hand once and then outlives several revisions
of the experiment behind it, which is exactly how a paper comes to quote a
result its own repository no longer contains.

The check is deliberately literal: resolve the declared path in the result
file, render it the way the document writes it, and require that text to be
present. Literal matching means a passing check is easy to trust and a failing
one says precisely what to look for. It does not attempt to find numbers in
prose on its own -- a citation is declared, not guessed, because a guess that
silently matches the wrong figure is worse than no check.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .manifest import Citation, ManifestError

#: `name`, or `name[3]`, or just `[3]` for a list at the document's root.
#: Negative indices count from the end, so a confidence interval's upper
#: bound can be cited as `ci[-1]` without hardcoding its length.
_SEGMENT = re.compile(r"^(?P<key>[^\[\]]*)(?P<indices>(?:\[-?\d+\])*)$")
_INDEX = re.compile(r"\[(-?\d+)\]")


class ResolutionError(Exception):
    """The declared path does not point at anything in the result file."""


def resolve(document: object, path: str) -> object:
    """The value at a dotted ``path``, with `[n]` for list positions.

    Raises ResolutionError naming the point at which the path left the
    document, which is the information needed to fix either the path or the
    experiment that stopped producing it.
    """
    if not path:
        return document

    here: object = document
    walked: list[str] = []
    for segment in path.split("."):
        match = _SEGMENT.match(segment)
        if match is None:
            msg = f"{path!r}: cannot parse segment {segment!r}"
            raise ResolutionError(msg)
        key = match.group("key")
        if key:
            if not isinstance(here, dict):
                where = ".".join(walked) or "<root>"
                msg = f"{path!r}: {where} is {type(here).__name__}, not a table"
                raise ResolutionError(msg)
            if key not in here:
                where = ".".join(walked) or "<root>"
                msg = f"{path!r}: no {key!r} in {where}"
                raise ResolutionError(msg)
            here = here[key]
            walked.append(key)
        for raw_index in _INDEX.findall(match.group("indices")):
            index = int(raw_index)
            if not isinstance(here, list):
                where = ".".join(walked) or "<root>"
                msg = f"{path!r}: {where} is {type(here).__name__}, not a list"
                raise ResolutionError(msg)
            if not -len(here) <= index < len(here):
                where = ".".join(walked) or "<root>"
                msg = f"{path!r}: {where} has {len(here)} entries, wanted [{index}]"
                raise ResolutionError(msg)
            here = here[index]
            walked.append(f"[{index}]")
    return here


@dataclass(frozen=True)
class CitationResult:
    """The outcome of checking one declared citation."""

    citation: Citation
    ok: bool
    detail: str
    expected_text: str | None = None

    def __str__(self) -> str:
        mark = "OK  " if self.ok else "WRONG"
        return f"  {mark}  {self.citation.document}: {self.detail}"


#: Characters prose uses for a minus sign, mapped to the one Python prints.
#: Without this, a negative figure written with a typographic minus could never
#: match its own source and so could never be verified -- every negative result
#: in a document was silently exempt from citation checking.
_MINUS_SIGNS = {
    "\u2212": "-",  # MINUS SIGN
    "\u2012": "-",  # FIGURE DASH
    "\u2013": "-",  # EN DASH
    "\u2010": "-",  # HYPHEN
    "\u2011": "-",  # NON-BREAKING HYPHEN
}


def _normalise_minus(text: str) -> str:
    """Fold the dashes prose uses for a minus onto ASCII, for comparison only.

    This widens what counts as a match; it never makes a wrong figure pass,
    because the digits either appear or they do not.
    """
    for char, ascii_char in _MINUS_SIGNS.items():
        text = text.replace(char, ascii_char)
    return text


def check(citation: Citation, root: Path) -> CitationResult:
    """Whether ``citation``'s document quotes the figure it claims to."""
    source = root / citation.source
    document = root / citation.document

    if not source.is_file():
        return CitationResult(citation, False, f"no result file at {citation.source}")
    if not document.is_file():
        return CitationResult(citation, False, f"no document at {citation.document}")

    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return CitationResult(citation, False, f"cannot read {citation.source}: {exc}")

    try:
        value = resolve(data, citation.path)
    except ResolutionError as exc:
        return CitationResult(citation, False, str(exc))

    try:
        expected = citation.rendered(value)
    except ManifestError as exc:
        return CitationResult(citation, False, str(exc))

    text = _normalise_minus(document.read_text(encoding="utf-8"))
    if _normalise_minus(expected) in text:
        return CitationResult(
            citation,
            True,
            f"quotes {expected} from {citation.source}:{citation.path}",
            expected,
        )
    return CitationResult(
        citation,
        False,
        (
            f"does not contain {expected!r}, which is "
            f"{citation.source}:{citation.path} as {citation.display}"
        ),
        expected,
    )


def check_all(citations: tuple[Citation, ...], root: Path) -> list[CitationResult]:
    return [check(citation, root) for citation in citations]
