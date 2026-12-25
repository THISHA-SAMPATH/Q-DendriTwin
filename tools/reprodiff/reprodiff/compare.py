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

"""Structural comparison of two result documents.

Re-running an experiment proves it still executes. It does not prove the
numbers a paper reports came from it. This module answers the narrower
question: does the freshly produced result still agree, field by field, with
the one that is committed alongside the claims?

The comparison is deliberately strict. A reproducibility check that tolerates
drift reports success in exactly the case it exists to catch, so the default
relative tolerance is 1e-9 -- tight enough that a genuine change in an
experiment's output cannot pass, loose enough to absorb the last bit of
floating-point noise from a different BLAS or a different core count.

Fields that are properties of the machine rather than of the result (wall
clock, timestamps, file sizes) are excluded by name or by path, declared in
the manifest rather than hardcoded here.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass
from fnmatch import fnmatchcase

#: Reported when a leaf's value changed.
CHANGED = "changed"
#: Reported when a key is present in the committed result and absent now.
MISSING = "missing"
#: Reported when a key appeared that the committed result does not have.
ADDED = "added"
#: Reported when a path holds a different kind of thing than it used to.
TYPE = "type"
#: Reported when a list changed length.
LENGTH = "length"


@dataclass(frozen=True)
class Difference:
    """One disagreement between a committed result and a regenerated one."""

    path: str
    kind: str
    expected: object = None
    actual: object = None

    def __str__(self) -> str:
        where = self.path or "<root>"
        if self.kind == MISSING:
            return f"{where}: in the committed result, not in the new one"
        if self.kind == ADDED:
            return f"{where}: in the new result, not in the committed one"
        if self.kind == LENGTH:
            return f"{where}: {self.expected} entries -> {self.actual}"
        if self.kind == TYPE:
            return f"{where}: {type(self.expected).__name__} -> {type(self.actual).__name__}"
        return f"{where}: {self.expected!r} -> {self.actual!r}"


def _join(path: str, key: str) -> str:
    return key if not path else f"{path}.{key}"


class Comparer:
    """Compares result documents under one set of tolerances and exclusions.

    ``ignore_names`` excludes a key wherever it appears, at any depth, which is
    convenient but blunt. ``ignore_paths`` excludes by dotted path and accepts
    shell-style wildcards, which is what a project should prefer once it knows
    where its machine-dependent fields live: excluding ``timing.seconds`` can
    never mask a field of the same name somewhere that matters.
    """

    def __init__(
        self,
        *,
        tolerance: float = 1e-9,
        ignore_names: frozenset[str] | set[str] | None = None,
        ignore_paths: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        if tolerance < 0:
            msg = f"tolerance must not be negative, got {tolerance}"
            raise ValueError(msg)
        self.tolerance = tolerance
        self.ignore_names = frozenset(ignore_names or ())
        self.ignore_paths = tuple(ignore_paths or ())

    def also_ignoring(self, paths: tuple[str, ...] | list[str]) -> Comparer:
        """A copy of this comparer with ``paths`` excluded as well.

        Returns a new instance rather than mutating, so one experiment's
        exclusions cannot leak into the next one's comparison.
        """
        if not paths:
            return self
        return Comparer(
            tolerance=self.tolerance,
            ignore_names=self.ignore_names,
            ignore_paths=(*self.ignore_paths, *paths),
        )

    def ignores(self, path: str, key: str) -> bool:
        """Whether the field at ``path``.``key`` is excluded from comparison."""
        if key in self.ignore_names:
            return True
        full = _join(path, key)
        return any(fnmatchcase(full, pattern) for pattern in self.ignore_paths)

    def compare(self, expected: object, actual: object) -> list[Difference]:
        """Every way ``actual`` disagrees with ``expected``, in path order."""
        return list(self._walk(expected, actual, ""))

    def _walk(self, expected: object, actual: object, path: str) -> Iterator[Difference]:
        if isinstance(expected, dict) and isinstance(actual, dict):
            yield from self._walk_mapping(expected, actual, path)
            return

        if isinstance(expected, list) and isinstance(actual, list):
            yield from self._walk_sequence(expected, actual, path)
            return

        # bool is a subclass of int, so this must precede the numeric branch:
        # otherwise True == 1 and the two compare equal without a word.
        if isinstance(expected, bool) or isinstance(actual, bool):
            if expected is not actual:
                yield Difference(path, CHANGED, expected, actual)
            return

        if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
            if not self._numbers_agree(float(expected), float(actual)):
                yield Difference(path, CHANGED, expected, actual)
            return

        if type(expected) is not type(actual):
            yield Difference(path, TYPE, expected, actual)
            return

        if expected != actual:
            yield Difference(path, CHANGED, expected, actual)

    def _walk_mapping(self, expected: dict, actual: dict, path: str) -> Iterator[Difference]:
        for key in sorted(set(expected) | set(actual)):
            if self.ignores(path, str(key)):
                continue
            here = _join(path, str(key))
            if key not in actual:
                yield Difference(here, MISSING, expected[key], None)
            elif key not in expected:
                yield Difference(here, ADDED, None, actual[key])
            else:
                yield from self._walk(expected[key], actual[key], here)

    def _walk_sequence(self, expected: list, actual: list, path: str) -> Iterator[Difference]:
        if len(expected) != len(actual):
            yield Difference(path, LENGTH, len(expected), len(actual))
            return
        for index, (left, right) in enumerate(zip(expected, actual, strict=True)):
            yield from self._walk(left, right, f"{path}[{index}]")

    def _numbers_agree(self, expected: float, actual: float) -> bool:
        if math.isnan(expected) and math.isnan(actual):
            # Two runs that both failed to produce a number agree about that.
            return True
        return math.isclose(expected, actual, rel_tol=self.tolerance, abs_tol=0.0)
