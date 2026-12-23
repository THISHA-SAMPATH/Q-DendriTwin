"""The documentation is checked, not trusted.

Milestone 7 found `/api/meta` describing the twin as planned, with a stiffness
overlay it refuses to serve, for an entire milestone. Milestone 8 found the
README announcing "Milestone 0 of 8 -- no application code, no models, and no
experimental results exist yet" over a project with seven milestones built, and
four other documents frozen at the milestone that wrote them.

Both have the same cause: a claim written in prose, correct when written, that
nothing re-reads. Prose drifts silently because nothing fails when it goes
stale. These tests are the cheapest available defence -- they cannot check that
a sentence is *true*, but they can check that a document has not been left
behind by the code it describes.

Deliberately not asserted here: wording, tone, or anything requiring judgement.
A test that fails because a paragraph was rephrased trains people to edit the
test.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"
ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"


def _docs() -> list[Path]:
    return sorted(DOCS.glob("*.md"))


def _prose_docs() -> list[Path]:
    """Every document except the ones whose job is to record the past.

    CHANGELOG and DECISIONS are append-only histories. "Not yet implemented" in
    a Milestone 2 changelog entry is a true statement about Milestone 2, and
    rewriting it would be falsifying the record.
    """
    skip = {"CHANGELOG.md", "DECISIONS.md", "EXPERIMENTS.md", "bp.txt"}
    return [p for p in _docs() if p.name not in skip]


class TestTheProjectDoesNotDescribeItselfAsUnbuilt:
    """Phrases that were true early and are now false."""

    STALE = (
        "no application code",
        "not yet a git repository",
        "no test suite exists yet",
        "not yet runnable",
        "milestone 0 of 8",
    )

    @pytest.mark.parametrize("phrase", STALE)
    def test_the_readme_does_not_claim_the_project_is_unbuilt(self, phrase: str) -> None:
        assert phrase not in README.read_text(encoding="utf-8").lower(), (
            f"README still says {phrase!r}. The project has been built since."
        )

    def test_no_document_claims_there_is_no_test_suite(self) -> None:
        for path in _prose_docs():
            text = path.read_text(encoding="utf-8").lower()
            assert "no test suite exists yet" not in text, path.name


class TestForwardPromisesAreKeptOrWithdrawn:
    """A promise of the form "arrives in Milestone N" must not outlive N.

    `docs/TESTING.md` and `docs/FRONTEND_ARCHITECTURE.md` both said Playwright
    "arrives in Milestone 7". Milestone 7 came and went. Nothing failed, because
    nothing was reading the sentence.

    A lapsed promise does not have to be *kept* to pass this test -- it has to
    stop being stated as a future fact. Withdrawing it explicitly, as the
    Playwright entry now does, is a legitimate resolution; leaving it is not.
    """

    #: A quoted promise is a *citation* of a past claim, not a claim. The
    #: Playwright entry in TESTING.md withdraws the promise by quoting it, which
    #: is the honest way to record a lapse and must not trip this test.
    PROMISE = re.compile(r'(?<!")arrives in Milestone (\d+)', re.IGNORECASE)

    def test_no_document_promises_a_milestone_that_has_passed(self) -> None:
        current = current_milestone()
        offenders: list[str] = []

        for path in _prose_docs():
            for line in path.read_text(encoding="utf-8").splitlines():
                match = self.PROMISE.search(line)
                if match and int(match.group(1)) <= current:
                    offenders.append(f"{path.name}: {line.strip()[:90]}")

        assert not offenders, (
            "These documents promise something for a milestone that has already "
            f"passed (current: {current}). Either deliver it or withdraw the "
            "promise explicitly:\n  " + "\n  ".join(offenders)
        )


class TestTheReadmeMatchesTheRunningSystem:
    def test_every_module_meta_serves_is_named_in_the_readme(self) -> None:
        """The README's module table is a claim about what exists.

        The only test in this file that needs the application imported, hence
        the skip: the rest read files and are environment-independent, which is
        deliberate -- documentation drift is not a property of one environment.
        """
        pytest.importorskip("fastapi")
        from app.routers.meta import _MODULES

        readme = README.read_text(encoding="utf-8").lower()
        for name, _probe, _milestone, _note in _MODULES:
            words = [w for w in name.split("_") if len(w) > 3]
            assert any(word in readme for word in words), (
                f"module {name!r} is served by /api/meta but the README does not mention it"
            )

    def test_the_readme_does_not_claim_uninstalled_dependencies(self) -> None:
        """It listed Flower and shadcn/ui under "Technology". Neither is
        installed, and ADR-0019 records that Flower was deliberately not used.

        The README may still *discuss* them -- it now explains why they are
        absent -- so this asserts they are not presented as part of the stack.
        """
        readme = README.read_text(encoding="utf-8")
        technology = readme.split("## Technology", 1)[1].split("##", 1)[0]

        for absent in ("Flower", "shadcn/ui"):
            if absent in technology:
                assert "not" in technology.lower(), (
                    f"{absent} appears in the Technology section without saying it is not used"
                )

    def test_the_readme_states_the_platform_is_not_a_pipeline(self) -> None:
        """The claim Milestone 7 established, and the easiest to lose.

        The modules do not form the chain the blueprint draws. A README that
        stops saying so has quietly resumed the overclaim.
        """
        readme = README.read_text(encoding="utf-8").lower()
        assert "not a pipeline" in readme or "one of its four links exists" in readme


class TestEveryADRReferenceResolves:
    """A docstring citing ADR-0029 is only as good as ADR-0029 existing."""

    REFERENCE = re.compile(r"ADR-(\d{4})")
    HEADING = re.compile(r"^## ADR-(\d{4})", re.MULTILINE)

    def _defined(self) -> set[str]:
        text = (DOCS / "DECISIONS.md").read_text(encoding="utf-8")
        return set(self.HEADING.findall(text))

    def _referenced(self) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {}
        roots = [
            (ROOT / "backend" / "app", "*.py"),
            (ROOT / "backend" / "modules", "*.py"),
            (ROOT / "backend" / "tests", "*.py"),
            (ROOT / "frontend" / "src", "*.ts"),
            (ROOT / "frontend" / "src", "*.tsx"),
            (ROOT / "experiments", "*.py"),
            (DOCS, "*.md"),
        ]
        for root, pattern in roots:
            if not root.exists():
                continue
            for path in root.rglob(pattern):
                for number in self.REFERENCE.findall(path.read_text(encoding="utf-8")):
                    found.setdefault(number, set()).add(path.name)
        return found

    def test_no_reference_points_at_a_missing_adr(self) -> None:
        defined = self._defined()
        dangling = {
            number: sorted(where)
            for number, where in self._referenced().items()
            if number not in defined
        }
        assert not dangling, f"references to ADRs that do not exist: {dangling}"

    def test_the_adrs_are_numbered_without_gaps(self) -> None:
        """A gap means one was deleted; a duplicate means two were written at
        once. Both make every citation ambiguous."""
        numbers = sorted(int(n) for n in self._defined())
        assert numbers == list(range(1, len(numbers) + 1)), (
            f"ADR numbering is not contiguous from 0001: {numbers}"
        )


def current_milestone() -> int:
    """The highest milestone `PROJECT_STATUS.md` marks complete.

    Read from the board rather than hard-coded, so this file does not itself
    become a thing that needs updating every milestone -- which is the failure
    it exists to catch.
    """
    text = (DOCS / "PROJECT_STATUS.md").read_text(encoding="utf-8")
    row = re.compile(r"^\|\s*(\d+)\s*\|[^|]*\|([^|]*)\|", re.MULTILINE)
    complete = [
        int(number) for number, status in row.findall(text) if "complete" in status.lower()
    ]
    assert complete, "no milestone on the board is marked complete"
    return max(complete)


def test_the_milestone_board_is_readable() -> None:
    """If this fails, every other check in this file is silently weakened."""
    assert current_milestone() >= 7
