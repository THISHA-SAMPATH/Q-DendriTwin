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

"""The declaration of what a project claims and where those claims come from.

A project describes its experiments and its cited figures in `reprodiff.toml`.
Keeping this out of code is the point: the tool must not know anything about
the project it is checking, and a reader must be able to see what is being
verified without reading Python.

TOML is read with the standard library's `tomllib`, so the tool has no
dependencies at all -- it runs wherever Python 3.11 runs.
"""

from __future__ import annotations

import shlex
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

MANIFEST_NAME = "reprodiff.toml"
DEFAULT_TOLERANCE = 1e-9


class ManifestError(Exception):
    """The manifest is missing, unreadable, or does not say what it must."""


@dataclass(frozen=True)
class Experiment:
    """A command that regenerates one or more result files."""

    name: str
    command: tuple[str, ...]
    produces: tuple[Path, ...]
    tags: frozenset[str] = frozenset()
    #: Minutes, for ordering and for warning before a long run. Advisory only.
    estimated_minutes: float | None = None
    #: Dotted paths excluded from comparison for this experiment only, on top
    #: of the manifest's own. For a result that legitimately cannot reproduce
    #: field for field -- a timing, which measures the machine rather than the
    #: code -- so that the exclusion sits next to the experiment that needs it
    #: and cannot silently weaken every other one.
    ignore_paths: tuple[str, ...] = ()

    def has_tag(self, tag: str) -> bool:
        return tag in self.tags


@dataclass(frozen=True)
class Citation:
    """A figure quoted in a document that must come from a result file."""

    document: Path
    source: Path
    path: str
    #: How the figure is written where it is quoted, e.g. "{:.3f}" or "{:.1%}".
    display: str = "{}"

    def rendered(self, value: object) -> str:
        """The text this citation expects to find in the document."""
        try:
            return self.display.format(value)
        except (TypeError, ValueError) as exc:
            msg = f"cannot render {self.source}:{self.path} with {self.display!r}: {exc}"
            raise ManifestError(msg) from exc


@dataclass(frozen=True)
class Manifest:
    """Everything the tool needs to check one project."""

    root: Path
    experiments: tuple[Experiment, ...] = ()
    citations: tuple[Citation, ...] = ()
    tolerance: float = DEFAULT_TOLERANCE
    ignore_names: frozenset[str] = frozenset()
    ignore_paths: tuple[str, ...] = ()
    tags: tuple[str, ...] = field(default=())

    def select(self, tag: str | None) -> tuple[Experiment, ...]:
        """The experiments carrying ``tag``, or all of them when it is None."""
        if tag is None:
            return self.experiments
        return tuple(e for e in self.experiments if e.has_tag(tag))

    def known_tags(self) -> tuple[str, ...]:
        seen: set[str] = set()
        for experiment in self.experiments:
            seen |= set(experiment.tags)
        return tuple(sorted(seen))


def find_manifest(start: Path) -> Path:
    """The nearest `reprodiff.toml` at or above ``start``."""
    start = start.resolve()
    candidates = [start, *start.parents] if start.is_dir() else list(start.parents)
    for directory in candidates:
        candidate = directory / MANIFEST_NAME
        if candidate.is_file():
            return candidate
    msg = f"no {MANIFEST_NAME} found at or above {start}"
    raise ManifestError(msg)


def _as_tuple(value: object, where: str) -> tuple[str, ...]:
    """A field that may be written as one string or a list of them."""
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return tuple(value)
    msg = f"{where} must be a string or a list of strings, got {value!r}"
    raise ManifestError(msg)


def _command(raw: object, where: str) -> tuple[str, ...]:
    """A command, written either as a string to split or as an argument list."""
    if isinstance(raw, str):
        parts = tuple(shlex.split(raw))
        if not parts:
            msg = f"{where}: command is empty"
            raise ManifestError(msg)
        return parts
    if isinstance(raw, list) and all(isinstance(item, str) for item in raw):
        if not raw:
            msg = f"{where}: command is empty"
            raise ManifestError(msg)
        return tuple(raw)
    msg = f"{where}: command must be a string or a list of strings"
    raise ManifestError(msg)


def _require(table: dict, key: str, where: str) -> object:
    if key not in table:
        msg = f"{where}: missing required field {key!r}"
        raise ManifestError(msg)
    return table[key]


#: Keys a declaration may carry. A misspelling, or a key that belongs in the
#: global table, is rejected rather than ignored: an `ignore_paths` written on
#: an experiment before the tool supported it was silently dropped, and the
#: experiment looked verified while nothing had been excluded.
EXPERIMENT_KEYS = frozenset(
    {"name", "command", "produces", "tags", "estimated_minutes", "ignore_paths"}
)
CITATION_KEYS = frozenset({"document", "source", "path", "display"})


def _reject_unknown(table: dict, known: frozenset[str], where: str) -> None:
    unknown = sorted(set(table) - known)
    if unknown:
        msg = f"{where}: unknown key(s): {', '.join(unknown)}"
        raise ManifestError(msg)


def _experiment(table: dict, index: int) -> Experiment:
    where = f"experiment #{index + 1}"
    name = _require(table, "name", where)
    if not isinstance(name, str) or not name.strip():
        msg = f"{where}: name must be a non-empty string"
        raise ManifestError(msg)
    where = f"experiment {name!r}"
    _reject_unknown(table, EXPERIMENT_KEYS, where)
    minutes = table.get("estimated_minutes")
    if minutes is not None and not isinstance(minutes, (int, float)):
        msg = f"{where}: estimated_minutes must be a number"
        raise ManifestError(msg)
    return Experiment(
        name=name,
        command=_command(_require(table, "command", where), where),
        produces=tuple(
            Path(p) for p in _as_tuple(_require(table, "produces", where), f"{where}.produces")
        ),
        tags=frozenset(_as_tuple(table.get("tags", []), f"{where}.tags")),
        estimated_minutes=float(minutes) if minutes is not None else None,
        ignore_paths=_as_tuple(table.get("ignore_paths", []), f"{where}.ignore_paths"),
    )


def _citation(table: dict, index: int) -> Citation:
    where = f"citation #{index + 1}"
    _reject_unknown(table, CITATION_KEYS, where)
    display = table.get("display", "{}")
    if not isinstance(display, str):
        msg = f"{where}: display must be a string"
        raise ManifestError(msg)
    path = _require(table, "path", where)
    if not isinstance(path, str):
        msg = f"{where}: path must be a string"
        raise ManifestError(msg)
    return Citation(
        document=Path(str(_require(table, "document", where))),
        source=Path(str(_require(table, "source", where))),
        path=path,
        display=display,
    )


def load(path: Path) -> Manifest:
    """Read and validate a manifest.

    Every path in the result is relative to the manifest's own directory, so
    the tool can be run from anywhere in the project.
    """
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        msg = f"cannot read {path}: {exc}"
        raise ManifestError(msg) from exc
    except tomllib.TOMLDecodeError as exc:
        msg = f"{path} is not valid TOML: {exc}"
        raise ManifestError(msg) from exc

    settings = raw.get("reprodiff", {})
    if not isinstance(settings, dict):
        msg = f"{path}: [reprodiff] must be a table"
        raise ManifestError(msg)

    tolerance = settings.get("tolerance", DEFAULT_TOLERANCE)
    if not isinstance(tolerance, (int, float)) or isinstance(tolerance, bool):
        msg = f"{path}: tolerance must be a number, got {tolerance!r}"
        raise ManifestError(msg)
    if tolerance < 0:
        msg = f"{path}: tolerance must not be negative"
        raise ManifestError(msg)

    experiments = raw.get("experiment", [])
    if not isinstance(experiments, list):
        msg = f"{path}: [[experiment]] must be a list of tables"
        raise ManifestError(msg)
    citations = raw.get("citation", [])
    if not isinstance(citations, list):
        msg = f"{path}: [[citation]] must be a list of tables"
        raise ManifestError(msg)

    parsed = tuple(_experiment(t, i) for i, t in enumerate(experiments))
    names = [e.name for e in parsed]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        msg = f"{path}: duplicate experiment name(s): {', '.join(duplicates)}"
        raise ManifestError(msg)

    return Manifest(
        root=path.parent,
        experiments=parsed,
        citations=tuple(_citation(t, i) for i, t in enumerate(citations)),
        tolerance=float(tolerance),
        ignore_names=frozenset(_as_tuple(settings.get("ignore", []), f"{path}: ignore")),
        ignore_paths=_as_tuple(settings.get("ignore_paths", []), f"{path}: ignore_paths"),
    )
