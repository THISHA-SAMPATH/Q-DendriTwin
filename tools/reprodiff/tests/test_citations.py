"""Checking that a document quotes the figure it claims to."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from helpers import committed, manifest_for

from reprodiff.citations import ResolutionError, check, resolve
from reprodiff.cli import CANNOT_CHECK, DISAGREED, OK, main
from reprodiff.manifest import Citation

RESULT = {
    "overall": {"dice_mean": 0.5777, "ci": [0.5624, 0.5933]},
    "empty_rate": 0.113,
    "by_device": {"toshiba": {"dice": 0.5409}},
    "strata": [{"rate": 0.063}, {"rate": 0.308}],
    "supported": False,
}


class TestResolve:
    def test_a_top_level_field(self) -> None:
        assert resolve(RESULT, "empty_rate") == pytest.approx(0.113)

    def test_a_nested_field(self) -> None:
        assert resolve(RESULT, "overall.dice_mean") == pytest.approx(0.5777)

    def test_a_field_two_tables_down(self) -> None:
        assert resolve(RESULT, "by_device.toshiba.dice") == pytest.approx(0.5409)

    def test_a_list_position(self) -> None:
        assert resolve(RESULT, "overall.ci[0]") == pytest.approx(0.5624)

    def test_a_field_inside_a_list_entry(self) -> None:
        assert resolve(RESULT, "strata[1].rate") == pytest.approx(0.308)

    def test_a_negative_index_counts_from_the_end(self) -> None:
        assert resolve(RESULT, "overall.ci[-1]") == pytest.approx(0.5933)

    def test_a_false_value_resolves_rather_than_looking_absent(self) -> None:
        assert resolve(RESULT, "supported") is False

    def test_an_empty_path_is_the_whole_document(self) -> None:
        assert resolve(RESULT, "") is RESULT


class TestResolveFailures:
    """A path that does not point anywhere must say where it left the document."""

    def test_an_absent_key_names_the_key(self) -> None:
        with pytest.raises(ResolutionError, match="dice_median"):
            resolve(RESULT, "overall.dice_median")

    def test_an_absent_key_names_where_it_was_looked_for(self) -> None:
        with pytest.raises(ResolutionError, match="overall"):
            resolve(RESULT, "overall.dice_median")

    def test_descending_into_a_number_is_an_error(self) -> None:
        with pytest.raises(ResolutionError, match="not a table"):
            resolve(RESULT, "empty_rate.mean")

    def test_indexing_something_that_is_not_a_list_is_an_error(self) -> None:
        with pytest.raises(ResolutionError, match="not a list"):
            resolve(RESULT, "empty_rate[0]")

    def test_an_index_past_the_end_reports_the_length(self) -> None:
        with pytest.raises(ResolutionError, match="2 entries"):
            resolve(RESULT, "overall.ci[9]")


class TestCheck:
    def test_a_document_that_quotes_the_figure_passes(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("Dice fell to 0.578.", encoding="utf-8")
        result = check(
            Citation(Path("README.md"), Path("results/r5.json"), "overall.dice_mean", "{:.3f}"),
            project,
        )
        assert result.ok, result.detail

    def test_a_document_that_does_not_is_caught(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("Dice fell to 0.61.", encoding="utf-8")
        result = check(
            Citation(Path("README.md"), Path("results/r5.json"), "overall.dice_mean", "{:.3f}"),
            project,
        )
        assert not result.ok
        assert "0.578" in result.detail

    def test_a_percentage_is_rendered_as_the_document_writes_it(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("Missed on 11.3% of scans.", encoding="utf-8")
        result = check(
            Citation(Path("README.md"), Path("results/r5.json"), "empty_rate", "{:.1%}"),
            project,
        )
        assert result.ok, result.detail

    def test_a_path_that_no_longer_resolves_is_reported(self, project: Path) -> None:
        # The case this catches in practice: the experiment was refactored and
        # the field renamed, while the prose kept the old number.
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("0.578", encoding="utf-8")
        result = check(
            Citation(Path("README.md"), Path("results/r5.json"), "overall.gone", "{:.3f}"),
            project,
        )
        assert not result.ok
        assert "gone" in result.detail

    def test_a_missing_result_file_is_reported(self, project: Path) -> None:
        (project / "README.md").write_text("0.578", encoding="utf-8")
        result = check(
            Citation(Path("README.md"), Path("results/absent.json"), "d", "{}"), project
        )
        assert not result.ok
        assert "no result file" in result.detail

    def test_a_missing_document_is_reported(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        result = check(
            Citation(Path("ABSENT.md"), Path("results/r5.json"), "empty_rate", "{}"),
            project,
        )
        assert not result.ok
        assert "no document" in result.detail

    def test_a_format_that_cannot_render_the_value_is_reported(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("x", encoding="utf-8")
        result = check(
            Citation(Path("README.md"), Path("results/r5.json"), "by_device", "{:.3f}"),
            project,
        )
        assert not result.ok
        assert "cannot render" in result.detail


class TestCiteCommand:
    def run(self, project: Path) -> tuple[int, str]:
        out = io.StringIO()
        code = main(["-m", str(project / "reprodiff.toml"), "cite"], out=out)
        return code, out.getvalue()

    def declare(self, project: Path, path: str, display: str) -> None:
        manifest_for(
            project,
            citations=(
                "[[citation]]\n"
                'document = "README.md"\n'
                'source = "results/r5.json"\n'
                f'path = "{path}"\n'
                f'display = "{display}"\n'
            ),
        )

    def test_a_holding_citation_passes(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("Dice 0.578.", encoding="utf-8")
        self.declare(project, "overall.dice_mean", "{:.3f}")
        code, output = self.run(project)
        assert code == OK
        assert "come from the results" in output

    def test_a_broken_citation_fails(self, project: Path) -> None:
        committed(project, "r5", RESULT)
        (project / "README.md").write_text("Dice 0.61.", encoding="utf-8")
        self.declare(project, "overall.dice_mean", "{:.3f}")
        code, output = self.run(project)
        assert code == DISAGREED
        assert "do not hold" in output

    def test_a_manifest_with_no_citations_cannot_check(self, project: Path) -> None:
        manifest_for(project)
        code, output = self.run(project)
        assert code == CANNOT_CHECK
        assert "no citations" in output


class TestNegativeIndices:
    def test_the_last_entry_is_reachable_without_knowing_the_length(self) -> None:
        assert resolve(RESULT, "overall.ci[-1]") == pytest.approx(0.5933)

    def test_an_index_past_the_start_is_refused(self) -> None:
        with pytest.raises(ResolutionError, match="2 entries"):
            resolve(RESULT, "overall.ci[-9]")

    def test_a_malformed_index_is_refused_rather_than_ignored(self) -> None:
        with pytest.raises(ResolutionError, match="cannot parse"):
            resolve(RESULT, "overall.ci[x]")
