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

"""Running experiments and restoring the repository afterwards.

Verification necessarily overwrites the committed results: the experiment
writes where it always writes. That makes the restore the safety-critical part
of this tool, not the comparison. If a run is interrupted -- a failed
experiment, a keyboard interrupt, a power cut -- the repository must not be
left holding regenerated numbers that quietly disagree with its own prose,
because that is indistinguishable from the drift the tool exists to catch.

So the committed results are copied aside before anything runs and restored in
a `finally`, and the restore reports separately from the verification. A run
that verified cleanly but failed to restore is not a success.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from .compare import Comparer, Difference
from .manifest import Experiment, Manifest

#: Nothing in the tool interprets these; they are the shell's to honour.
_ENCODING = "utf-8"


@dataclass
class ExperimentResult:
    """What happened to one experiment."""

    experiment: Experiment
    status: str  # "ok" | "differs" | "failed" | "missing"
    differences: dict[str, list[Difference]] = field(default_factory=dict)
    detail: str = ""
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def summary(self) -> str:
        if self.status == "ok":
            produced = ", ".join(p.name for p in self.experiment.produces)
            return f"OK  {produced} reproduces"
        if self.status == "failed":
            return f"FAILED  {self.detail}"
        if self.status == "missing":
            return f"MISSING  {self.detail}"
        total = sum(len(d) for d in self.differences.values())
        return f"DIFFERS  {total} field(s)"


@dataclass
class RunReport:
    """The outcome of a whole verification run."""

    results: list[ExperimentResult] = field(default_factory=list)
    restored: bool = True
    restore_detail: str = ""

    @property
    def ok(self) -> bool:
        return self.restored and all(result.ok for result in self.results)

    @property
    def failures(self) -> list[ExperimentResult]:
        return [result for result in self.results if not result.ok]


@contextmanager
def preserved(paths: list[Path], backup_root: Path, *, clear: bool = False) -> Iterator[None]:
    """Keep ``paths`` safe for the duration, then put them back.

    Files that do not exist yet are remembered as absences and removed again
    afterwards, so verifying a brand-new experiment does not leave its first
    output behind looking like a committed baseline.

    ``clear`` removes each file once it is stashed. The runner needs this: if
    an experiment silently stops writing one of its outputs, the committed
    file is still sitting there, and comparing it against itself passes. That
    is the one failure a reproducibility check must never report as success,
    so the fresh output has to be a file the experiment actually wrote.
    """
    backup_root.mkdir(parents=True, exist_ok=True)
    saved: dict[Path, Path | None] = {}
    for index, path in enumerate(paths):
        if path.is_file():
            # Index-prefixed: two experiments may produce the same file name.
            stashed = backup_root / f"{index:03d}-{path.name}"
            shutil.copy2(path, stashed)
            saved[path] = stashed
            if clear:
                path.unlink()
        else:
            saved[path] = None
    try:
        yield
    finally:
        for path, stashed in saved.items():
            if stashed is None:
                if path.is_file():
                    path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(stashed, path)


def _load(path: Path) -> object:
    return json.loads(path.read_text(encoding=_ENCODING))


def run_experiment(
    experiment: Experiment,
    manifest: Manifest,
    comparer: Comparer,
    *,
    backup_root: Path,
    timeout: float | None = None,
    announce: Callable[[str], None] = lambda _: None,
) -> ExperimentResult:
    """Run one experiment and compare what it produced against the baseline."""
    produces = [manifest.root / p for p in experiment.produces]
    missing_baseline = [p for p in produces if not p.is_file()]

    baselines: dict[Path, object] = {}
    for path in produces:
        if path.is_file():
            try:
                baselines[path] = _load(path)
            except (OSError, json.JSONDecodeError) as exc:
                return ExperimentResult(
                    experiment, "failed", detail=f"baseline {path.name} unreadable: {exc}"
                )

    started = time.monotonic()
    with preserved(produces, backup_root / experiment.name, clear=True):
        try:
            completed = subprocess.run(  # noqa: S603 - the manifest is the project's own
                list(experiment.command),
                cwd=manifest.root,
                capture_output=True,
                text=True,
                encoding=_ENCODING,
                errors="replace",
                timeout=timeout,
                check=False,
                env={**os.environ, "PYTHONIOENCODING": _ENCODING},
            )
        except FileNotFoundError as exc:
            return ExperimentResult(
                experiment,
                "failed",
                detail=f"cannot run {experiment.command[0]!r}: {exc}",
                seconds=time.monotonic() - started,
            )
        except subprocess.TimeoutExpired:
            return ExperimentResult(
                experiment,
                "failed",
                detail=f"timed out after {timeout:g}s",
                seconds=time.monotonic() - started,
            )

        elapsed = time.monotonic() - started

        if completed.returncode != 0:
            tail = (completed.stderr or completed.stdout or "").strip().splitlines()
            excerpt = tail[-1] if tail else "no output"
            announce(f"      {excerpt}")
            return ExperimentResult(
                experiment,
                "failed",
                detail=f"exit {completed.returncode}: {excerpt}",
                seconds=elapsed,
            )

        not_produced = [p for p in produces if not p.is_file()]
        if not_produced:
            names = ", ".join(p.name for p in not_produced)
            return ExperimentResult(
                experiment, "failed", detail=f"did not write {names}", seconds=elapsed
            )

        differences: dict[str, list[Difference]] = {}
        for path in produces:
            if path in missing_baseline:
                continue
            try:
                fresh = _load(path)
            except (OSError, json.JSONDecodeError) as exc:
                return ExperimentResult(
                    experiment,
                    "failed",
                    detail=f"produced unreadable {path.name}: {exc}",
                    seconds=elapsed,
                )
            found = comparer.compare(baselines[path], fresh)
            if found:
                differences[path.name] = found

    if missing_baseline and not differences:
        names = ", ".join(p.name for p in missing_baseline)
        return ExperimentResult(
            experiment,
            "missing",
            detail=f"no committed baseline for {names} -- nothing to compare",
            seconds=elapsed,
        )
    if differences:
        return ExperimentResult(experiment, "differs", differences, seconds=elapsed)
    return ExperimentResult(experiment, "ok", seconds=elapsed)


def run(
    manifest: Manifest,
    experiments: tuple[Experiment, ...],
    *,
    backup_root: Path,
    timeout: float | None = None,
    announce: Callable[[str], None] = print,
    stop_early: bool = False,
) -> RunReport:
    """Run ``experiments`` and report on all of them."""
    report = RunReport()
    comparer = Comparer(
        tolerance=manifest.tolerance,
        ignore_names=manifest.ignore_names,
        ignore_paths=manifest.ignore_paths,
    )

    for experiment in experiments:
        announce(f"-> {experiment.name}")
        result = run_experiment(
            experiment,
            manifest,
            comparer.also_ignoring(experiment.ignore_paths),
            backup_root=backup_root,
            timeout=timeout,
            announce=announce,
        )
        report.results.append(result)
        announce(f"  {result.summary()}")
        for name, found in result.differences.items():
            for difference in found[:20]:
                announce(f"      {name}: {difference}")
            if len(found) > 20:
                announce(f"      ... and {len(found) - 20} more in {name}")
        if stop_early and not result.ok:
            break

    try:
        shutil.rmtree(backup_root, ignore_errors=True)
    except OSError as exc:  # pragma: no cover - best effort tidy-up
        report.restore_detail = f"could not remove {backup_root}: {exc}"
    return report
