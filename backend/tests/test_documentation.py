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


class TestEveryPreRegisteredClaimIsReconciled:
    """Pre-registration without outcome reporting hides selective reporting.

    `EXPERIMENTS.md` states that outcomes are recorded against claims "including
    failures". For five milestones they were not: the file said no experiments
    had been run while fifteen were written up below it, and every claim kept a
    `—` verdict. A reader could not tell an untested claim from a failed one,
    which is precisely the failure pre-registration exists to prevent
    (ADR-0036).

    These tests do not check that a verdict is *correct* -- nothing in a text
    file can. They check that every registered claim has one.
    """

    #: Claim ids as they appear in the register: "| 1.2 | ... |".
    #: The letter suffix matters: claim 1.2b was added in December and the
    #: first version of this pattern, `(\d+\.\d+)`, silently skipped it, so
    #: the tally under-counted FAIL by one and this test still passed.
    CLAIM = re.compile(r"^\|\s*(\d+\.\d+[a-z]?)\s*\|", re.MULTILINE)
    VERDICTS = ("PASS", "FAIL", "NOT TESTED", "not reconciled")

    def _split(self) -> tuple[str, str]:
        text = (DOCS / "EXPERIMENTS.md").read_text(encoding="utf-8")
        marker = "## Outcome reconciliation"
        assert marker in text, (
            "EXPERIMENTS.md has no outcome reconciliation section. The register "
            "is only half the protocol; see ADR-0036."
        )
        head, _, tail = text.partition(marker)
        return head, tail

    def test_the_register_is_not_empty_of_outcomes(self) -> None:
        _, reconciliation = self._split()
        assert self.CLAIM.search(reconciliation), "reconciliation lists no claims"

    def test_every_registered_claim_has_a_verdict(self) -> None:
        register, reconciliation = self._split()
        registered = set(self.CLAIM.findall(register))
        reconciled = set(self.CLAIM.findall(reconciliation))
        assert registered, "no pre-registered claims found -- did the format change?"

        missing = sorted(registered - reconciled, key=lambda c: [int(p) for p in c.split(".")])
        assert not missing, (
            f"{len(missing)} pre-registered claim(s) have no recorded outcome: "
            f"{', '.join(missing)}. A claim whose result is never filled in is a "
            f"claim that was not tested -- say so explicitly (ADR-0036)."
        )

    def test_each_reconciled_row_states_one_of_the_four_verdicts(self) -> None:
        _, reconciliation = self._split()
        bad = [
            line
            for line in reconciliation.splitlines()
            if self.CLAIM.match(line) and not any(v in line for v in self.VERDICTS)
        ]
        assert not bad, (
            "reconciliation rows without a verdict:\n"
            + "\n".join(bad[:5])
            + f"\nUse one of: {', '.join(self.VERDICTS)}."
        )

    def test_the_file_does_not_claim_nothing_has_run(self) -> None:
        text = (DOCS / "EXPERIMENTS.md").read_text(encoding="utf-8")
        assert "no experiments have been run" not in text.lower(), (
            "EXPERIMENTS.md still says no experiments have been run. It said that "
            "for five milestones while fifteen were being written up below it."
        )

    def test_the_stated_tally_matches_the_rows(self) -> None:
        """The first version of the tally line was counted by hand and was wrong.

        It claimed 22 registered claims with 8 PASS and 8 unreconciled; there
        are 27, with 16 and 5. A summary that disagrees with the table above it
        is worse than no summary, because a reader checks the summary.
        """
        _, reconciliation = self._split()
        counted: dict[str, int] = dict.fromkeys(self.VERDICTS, 0)
        for line in reconciliation.splitlines():
            if not self.CLAIM.match(line):
                continue
            #: Most specific first: "not reconciled" must not be read as a row
            #: that merely mentions a verdict word.
            for verdict in self.VERDICTS[::-1]:
                if verdict in line:
                    counted[verdict] += 1
                    break

        total = sum(counted.values())
        tally = reconciliation[reconciliation.index("### Tally") :]
        for verdict, number in counted.items():
            assert f"{number} {verdict}" in tally, (
                f"tally says something other than {number} {verdict!r}; "
                f"counted from the rows: {counted} (total {total})"
            )
        assert f"**{total}** registered" in tally, (
            f"tally does not state {total} registered claims; counted {counted}"
        )


class TestTheProductDocDoesNotPromiseWhatTheProductLacks:
    """PRODUCT.md promised three to eight plain-English rules for months.

    The extractor returns exactly one, as feature algebra, with no IF/THEN
    structure. A reviewer who reads the product document and then uses the
    product finds that gap in one click, and it is the cheapest kind of
    credibility to lose. ADR-0026 and E8 explain why the faithful rule is the
    ugly one.
    """

    @property
    def text(self) -> str:
        return (DOCS / "PRODUCT.md").read_text(encoding="utf-8")

    def test_the_old_promise_is_never_made_unqualified(self) -> None:
        # The phrase is still in the file, quoted, because the correction is
        # worth more than a silent deletion would be. What must never happen
        # is the phrase appearing without the retraction next to it.
        text = self.text
        if "three to eight plain-English" in text:
            assert "not what the product does" in text, (
                "PRODUCT.md promises three to eight plain-English rules "
                "without retracting it; the extractor returns one or two"
            )

    def test_it_says_how_many_rules_are_actually_served(self) -> None:
        # Matched on meaning rather than an exact phrase. The first version of
        # this test pinned the literal "one Boolean rule", so serving a model
        # that returns two (ADR-0055) failed a test about honesty for being
        # honest about a different number.
        lowered = self.text.lower()
        assert any(
            phrase in lowered for phrase in ("one boolean rule", "one or two boolean rules")
        ), "PRODUCT.md must state how many rules a scan actually produces"

    def test_it_admits_the_rules_are_not_plain_english(self) -> None:
        lowered = self.text.lower()
        assert "not plain english" in lowered or "feature algebra" in lowered

    def test_it_keeps_the_reason_the_readable_rules_were_rejected(self) -> None:
        # Without the fidelity figure this reads as an excuse rather than a
        # measurement, and the measurement is the whole defence.
        assert "0.442" in self.text


class TestNoDocumentStillSaysTheModelWasNeverExternallyEvaluated:
    """R5 evaluated it on BUS-BRA. Before that, several places said otherwise.

    The API served this claim in its own note to every caller, long after the
    external validation was run and written up, which is exactly the drift
    reprodiff's citation check exists to catch in prose.
    """

    STALE = "never been evaluated on another"

    def test_the_api_note_does_not_say_it(self) -> None:
        source = (ROOT / "backend" / "app" / "routers" / "diagnostics.py").read_text(
            encoding="utf-8"
        )
        assert self.STALE not in source, (
            "the diagnostics note claims the model was never externally "
            "evaluated; R5 evaluated it on BUS-BRA and it did not transfer"
        )

    def test_no_document_says_it(self) -> None:
        for path in [README, *sorted(DOCS.glob("*.md"))]:
            text = path.read_text(encoding="utf-8")
            assert self.STALE not in text, f"{path.name} still claims it"


# ---------------------------------------------------------------------------
# The overview page quotes the claim register. Nothing re-read those figures
# either, and they are the first thing a reader sees -- a stale number there is
# worse than a stale number in a document, because it is the number that gets
# believed.
# ---------------------------------------------------------------------------

LANDING = ROOT / "frontend" / "src" / "app" / "Landing.tsx"
EXPERIMENTS = DOCS / "EXPERIMENTS.md"


def _landing() -> str:
    return LANDING.read_text(encoding="utf-8")


def _register_verdict(claim_id: str) -> str | None:
    """The verdict the results table records for one claim, or None.

    EXPERIMENTS.md holds two tables with the same ids: what was registered in
    advance, whose cells are still em dashes, and what came back. Only the
    second carries a verdict, so a row without one is the wrong table.
    """
    for line in EXPERIMENTS.read_text(encoding="utf-8").splitlines():
        if not line.startswith(f"| {claim_id} |"):
            continue
        if "**PASS**" in line:
            return "PASS"
        if "**FAIL**" in line:
            return "FAIL"
    return None


def test_the_overview_page_tally_matches_the_register() -> None:
    #: All four counts, not just the first two. An earlier version summed PASS
    #: and FAIL for the total, which would have made the page understate the
    #: register by one the moment a claim was recorded NOT TESTED -- hiding
    #: exactly the state this register exists to make visible.
    tally = re.search(
        r"\*\*(\d+) PASS · (\d+) FAIL · (\d+) not reconciled · (\d+) NOT TESTED",
        EXPERIMENTS.read_text(encoding="utf-8"),
    )
    assert tally is not None, "EXPERIMENTS.md no longer states a tally in the expected form"
    passes, fails, unreconciled, untested = tally.groups()

    page = _landing()
    assert f"{passes} pass, {fails} fail" in page, (
        f"the overview page does not say '{passes} pass, {fails} fail'. "
        "The register moved and the page did not follow."
    )

    total = int(passes) + int(fails) + int(unreconciled) + int(untested)
    assert f"of {total} registered claims" in page, (
        f"the overview page does not say 'of {total} registered claims'"
    )


#: The page writes its counts twice: as figures, which the test above checks,
#: and spelled out in prose, which nothing checked. Three of those words were
#: found stale at once in December -- one of them "thirty-nine" when the
#: register had said forty-two for a week and then forty-five -- because the
#: figures beside them were updated and the sentences were not. A reader meets
#: the sentence first.
_ONES = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_TENS = {
    2: "twenty",
    3: "thirty",
    4: "forty",
    5: "fifty",
    6: "sixty",
    7: "seventy",
    8: "eighty",
    9: "ninety",
}


_TEENS = (
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)


def _in_words(value: int) -> str:
    """English for 10-99, the range a claim or failure count lives in.

    The teens are not tens-plus-ones and need their own table; a first version
    of this helper started at twenty and crashed on nineteen failures.
    """
    assert 10 <= value <= 99, f"only 10-99 is supported, got {value}"
    if value < 20:
        return _TEENS[value - 10]
    tens, ones = divmod(value, 10)
    return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")


def test_the_overview_page_spells_its_counts_consistently() -> None:
    tally = re.search(
        r"\*\*(\d+) PASS · (\d+) FAIL · (\d+) not reconciled · (\d+) NOT TESTED",
        EXPERIMENTS.read_text(encoding="utf-8"),
    )
    assert tally is not None, "EXPERIMENTS.md no longer states a tally in the expected form"
    passes, fails, unreconciled, untested = (int(group) for group in tally.groups())
    total = passes + fails + unreconciled + untested

    page = _landing()
    wanted = {_in_words(total), _in_words(fails)}
    #: One pattern matching a whole number-word, hyphen included. Searching for
    #: each candidate separately looked right and was not: a bare `\bforty\b`
    #: matches inside "forty-five", because the hyphen is a word boundary, so
    #: every correct page reported a stale "forty".
    known = {_in_words(value) for value in range(10, 100)}
    token = re.compile(
        r"\b(?:ten|eleven|twelve|thir|four|fif|six|seven|eigh|nine)teen\b"
        r"|\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:-\w+)?\b",
        re.IGNORECASE,
    )
    found = {match.group(0).lower() for match in token.finditer(page)} & known
    stale = found - wanted
    assert not stale, (
        f"the overview page spells out {sorted(stale)}, but the register says "
        f"{total} claims with {fails} failing, which is written "
        f"{sorted(wanted)}. The figures were updated and the prose was not."
    )


@pytest.mark.parametrize(
    ("claim_id", "verdict"),
    re.findall(
        r"id: '([\d.]+[a-z]?)',.*?pass: (true|false),",
        LANDING.read_text(encoding="utf-8"),
        re.DOTALL,
    ),
)
def test_every_claim_quoted_on_the_overview_page_matches_the_register(
    claim_id: str, verdict: str
) -> None:
    """A page that advertises a failure must not quietly turn it into a pass."""
    recorded = _register_verdict(claim_id)
    assert recorded is not None, (
        f"the overview page quotes claim {claim_id}, which the results table in "
        "EXPERIMENTS.md does not record"
    )
    expected = "PASS" if verdict == "true" else "FAIL"
    assert recorded == expected, (
        f"the overview page shows claim {claim_id} as {expected}; the register "
        f"records {recorded}"
    )
