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

"""Command line interface.

Exit codes are the contract, because this runs in CI more often than it runs
in a terminal:

    0  everything checked agreed
    1  something disagreed -- a result drifted, or a document quotes a figure
       its result file does not contain
    2  the tool could not do its job (no manifest, bad manifest, bad arguments)

The distinction between 1 and 2 matters: 1 is a finding about the project, 2
is a problem with the check itself, and a pipeline should treat them
differently.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from . import __version__, citations, runner
from . import manifest as manifest_module
from .manifest import Manifest, ManifestError

OK = 0
DISAGREED = 1
CANNOT_CHECK = 2


def _load(args: argparse.Namespace) -> Manifest:
    path = Path(args.manifest) if args.manifest else manifest_module.find_manifest(Path.cwd())
    return manifest_module.load(path)


def _verify(args: argparse.Namespace, out: TextIO) -> int:
    loaded = _load(args)
    selected = loaded.select(args.tag)

    if args.only:
        wanted = set(args.only)
        unknown = wanted - {e.name for e in loaded.experiments}
        if unknown:
            missing = ", ".join(sorted(unknown))
            known = ", ".join(e.name for e in loaded.experiments) or "none declared"
            print(f"no such experiment: {missing}", file=out)
            print(f"declared: {known}", file=out)
            return CANNOT_CHECK
        selected = tuple(e for e in selected if e.name in wanted)

    if not selected:
        if args.tag:
            tags = ", ".join(loaded.known_tags()) or "none"
            print(
                f"no experiment carries the tag {args.tag!r} (declared: {tags})",
                file=out,
            )
        else:
            print("the manifest declares no experiments", file=out)
        return CANNOT_CHECK

    total = sum(e.estimated_minutes or 0 for e in selected)
    estimate = f", about {total:.0f} min" if total else ""
    print(f"reprodiff: {len(selected)} experiment(s){estimate}", file=out)

    if args.dry_run:
        for experiment in selected:
            produced = ", ".join(str(p) for p in experiment.produces)
            print(f"-> {experiment.name}: {' '.join(experiment.command)}", file=out)
            print(f"     would check {produced}", file=out)
        return OK

    with tempfile.TemporaryDirectory(prefix="reprodiff-") as temporary:
        report = runner.run(
            loaded,
            selected,
            backup_root=Path(temporary) / "baselines",
            timeout=args.timeout,
            announce=lambda line: print(line, file=out),
            stop_early=args.stop_early,
        )

    print("", file=out)
    if report.failures:
        print(
            f"{len(report.failures)} of {len(report.results)} did not reproduce:",
            file=out,
        )
        for failure in report.failures:
            print(f"  {failure.experiment.name}: {failure.summary()}", file=out)
        return DISAGREED
    print(f"all {len(report.results)} reproduced the committed results.", file=out)
    return OK


def _cite(args: argparse.Namespace, out: TextIO) -> int:
    loaded = _load(args)
    if not loaded.citations:
        print("the manifest declares no citations", file=out)
        return CANNOT_CHECK

    print(f"reprodiff: {len(loaded.citations)} citation(s)", file=out)
    results = citations.check_all(loaded.citations, loaded.root)
    for result in results:
        print(str(result), file=out)

    wrong = [result for result in results if not result.ok]
    print("", file=out)
    if wrong:
        print(f"{len(wrong)} of {len(results)} citation(s) do not hold.", file=out)
        return DISAGREED
    print(f"all {len(results)} cited figures come from the results.", file=out)
    return OK


def _check(args: argparse.Namespace, out: TextIO) -> int:
    """Both halves. The exit code is the worse of the two."""
    loaded = _load(args)
    first = _verify(args, out) if loaded.experiments else OK
    print("", file=out)
    second = _cite(args, out) if loaded.citations else OK
    if not loaded.experiments and not loaded.citations:
        print("the manifest declares nothing to check", file=out)
        return CANNOT_CHECK
    return max(first, second)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reprodiff",
        description=(
            "Check that a project's reported results still come from its code: "
            "re-run each experiment and diff the fresh output against the "
            "committed one, and check that figures quoted in documents resolve "
            "to a path in a result file."
        ),
    )
    parser.add_argument("--version", action="version", version=f"reprodiff {__version__}")
    parser.add_argument(
        "-m",
        "--manifest",
        help=f"path to {manifest_module.MANIFEST_NAME} (default: search upwards)",
    )

    commands = parser.add_subparsers(dest="command")

    verify = commands.add_parser("verify", help="re-run experiments and diff the results")
    verify.add_argument("-t", "--tag", help="only experiments carrying this tag")
    verify.add_argument("--only", nargs="+", metavar="NAME", help="only these experiments")
    verify.add_argument(
        "--timeout", type=float, help="seconds before an experiment is abandoned"
    )
    verify.add_argument("--stop-early", action="store_true", help="stop at the first failure")
    verify.add_argument(
        "--dry-run", action="store_true", help="list what would run, run nothing"
    )
    verify.set_defaults(handler=_verify)

    cite = commands.add_parser("cite", help="check figures quoted in documents")
    cite.set_defaults(handler=_cite)

    check = commands.add_parser("check", help="verify and cite together")
    check.add_argument("-t", "--tag", help="only experiments carrying this tag")
    check.add_argument("--only", nargs="+", metavar="NAME", help="only these experiments")
    check.add_argument(
        "--timeout", type=float, help="seconds before an experiment is abandoned"
    )
    check.add_argument("--stop-early", action="store_true", help="stop at the first failure")
    check.add_argument(
        "--dry-run", action="store_true", help="list what would run, run nothing"
    )
    check.set_defaults(handler=_check)

    return parser


def main(argv: Sequence[str] | None = None, out: TextIO | None = None) -> int:
    out = out if out is not None else sys.stdout
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if getattr(args, "handler", None) is None:
        parser.print_help(out)
        return CANNOT_CHECK

    try:
        return args.handler(args, out)
    except ManifestError as exc:
        print(f"reprodiff: {exc}", file=out)
        return CANNOT_CHECK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
