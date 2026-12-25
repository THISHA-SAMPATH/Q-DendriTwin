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

"""Running experiments, and the restore that must survive anything."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from helpers import committed, manifest_for, write_experiment

from reprodiff.cli import CANNOT_CHECK, DISAGREED, OK, main
from reprodiff.runner import preserved


def build(project: Path, name: str, payload: dict, **kwargs: object) -> None:
    """Declare one experiment that writes ``payload``, with a matching baseline."""
    command = write_experiment(project, name, payload, **kwargs)
    manifest_for(
        project,
        experiments=(
            f'[[experiment]]\nname = "{name}"\ncommand = {command}\n'
            f'produces = "results/{name}.json"\ntags = ["fast"]\n'
        ),
        settings=kwargs.pop("settings", ""),
    )


def run(project: Path, *argv: str) -> tuple[int, str]:
    import io

    out = io.StringIO()
    code = main(["-m", str(project / "reprodiff.toml"), *argv], out=out)
    return code, out.getvalue()


class TestPreserved:
    """The safety-critical part: the repository must come back as it was."""

    def test_a_file_is_restored_after_being_overwritten(self, project: Path) -> None:
        target = project / "results" / "a.json"
        target.write_text('{"dice": 0.578}', encoding="utf-8")
        with preserved([target], project / "backup"):
            target.write_text('{"dice": 0.999}', encoding="utf-8")
        assert json.loads(target.read_text(encoding="utf-8")) == {"dice": 0.578}

    def test_a_file_is_restored_even_when_the_body_raises(self, project: Path) -> None:
        # An experiment that crashes must not leave its half-written output in
        # place looking like a committed result.
        target = project / "results" / "a.json"
        target.write_text("original", encoding="utf-8")
        with pytest.raises(RuntimeError), preserved([target], project / "backup"):
            target.write_text("regenerated", encoding="utf-8")
            raise RuntimeError("the experiment died")
        assert target.read_text(encoding="utf-8") == "original"

    def test_a_file_is_restored_after_being_deleted(self, project: Path) -> None:
        target = project / "results" / "a.json"
        target.write_text("original", encoding="utf-8")
        with preserved([target], project / "backup"):
            target.unlink()
        assert target.read_text(encoding="utf-8") == "original"

    def test_a_file_that_did_not_exist_is_removed_again(self, project: Path) -> None:
        # Verifying a brand-new experiment must not leave its first output
        # behind, where it would become a baseline nobody committed.
        target = project / "results" / "new.json"
        with preserved([target], project / "backup"):
            target.write_text("fresh", encoding="utf-8")
        assert not target.exists()

    def test_several_files_with_the_same_name_do_not_collide(self, project: Path) -> None:
        (project / "one").mkdir()
        (project / "two").mkdir()
        first, second = project / "one" / "r.json", project / "two" / "r.json"
        first.write_text("first", encoding="utf-8")
        second.write_text("second", encoding="utf-8")
        with preserved([first, second], project / "backup"):
            first.write_text("x", encoding="utf-8")
            second.write_text("y", encoding="utf-8")
        assert first.read_text(encoding="utf-8") == "first"
        assert second.read_text(encoding="utf-8") == "second"


class TestVerify:
    def test_an_experiment_that_reproduces_passes(self, project: Path) -> None:
        payload = {"dice": 0.5777, "n": 1875}
        build(project, "r5", payload)
        committed(project, "r5", payload)
        code, output = run(project, "verify")
        assert code == OK
        assert "reproduced the committed results" in output

    def test_a_changed_number_is_caught(self, project: Path) -> None:
        build(project, "r5", {"dice": 0.5778})
        committed(project, "r5", {"dice": 0.5777})
        code, output = run(project, "verify")
        assert code == DISAGREED
        assert "0.5777 -> 0.5778" in output

    def test_the_committed_result_is_put_back_after_a_mismatch(self, project: Path) -> None:
        # The case that matters most: a failed check must not itself change the
        # numbers the project documents.
        build(project, "r5", {"dice": 0.9999})
        baseline = committed(project, "r5", {"dice": 0.5777})
        run(project, "verify")
        assert json.loads(baseline.read_text(encoding="utf-8")) == {"dice": 0.5777}

    def test_the_committed_result_is_put_back_after_a_crash(self, project: Path) -> None:
        build(project, "r5", {"dice": 0.9999}, fail=True)
        baseline = committed(project, "r5", {"dice": 0.5777})
        code, _ = run(project, "verify")
        assert code == DISAGREED
        assert json.loads(baseline.read_text(encoding="utf-8")) == {"dice": 0.5777}

    def test_an_experiment_that_exits_nonzero_is_reported_as_failed(
        self, project: Path
    ) -> None:
        build(project, "r5", {"dice": 0.5777}, fail=True)
        committed(project, "r5", {"dice": 0.5777})
        code, output = run(project, "verify")
        assert code == DISAGREED
        assert "FAILED" in output

    def test_an_experiment_that_writes_nothing_is_reported(self, project: Path) -> None:
        build(project, "r5", {}, writes=False)
        committed(project, "r5", {"dice": 0.5777})
        code, output = run(project, "verify")
        assert code == DISAGREED
        assert "did not write" in output

    def test_a_missing_baseline_is_reported_not_silently_accepted(self, project: Path) -> None:
        build(project, "r5", {"dice": 0.5777})
        code, output = run(project, "verify")
        assert "MISSING" in output
        assert code == DISAGREED

    def test_timing_fields_can_be_excluded(self, project: Path) -> None:
        command = write_experiment(project, "r5", {"dice": 0.5777, "wall_clock_s": 99.9})
        manifest_for(
            project,
            settings='ignore = ["wall_clock_s"]\n',
            experiments=(
                f'[[experiment]]\nname = "r5"\ncommand = {command}\n'
                'produces = "results/r5.json"\n'
            ),
        )
        committed(project, "r5", {"dice": 0.5777, "wall_clock_s": 26.2})
        code, _ = run(project, "verify")
        assert code == OK


class TestSelection:
    def test_a_tag_selects_a_subset(self, project: Path) -> None:
        payload = {"d": 1}
        build(project, "r5", payload)
        committed(project, "r5", payload)
        code, output = run(project, "verify", "--tag", "fast")
        assert code == OK
        assert "1 experiment(s)" in output

    def test_an_unknown_tag_says_what_tags_exist(self, project: Path) -> None:
        build(project, "r5", {"d": 1})
        code, output = run(project, "verify", "--tag", "nonexistent")
        assert code == CANNOT_CHECK
        assert "fast" in output

    def test_an_unknown_experiment_name_is_refused(self, project: Path) -> None:
        build(project, "r5", {"d": 1})
        code, output = run(project, "verify", "--only", "r9")
        assert code == CANNOT_CHECK
        assert "no such experiment" in output

    def test_a_dry_run_changes_nothing(self, project: Path) -> None:
        build(project, "r5", {"dice": 0.9999})
        baseline = committed(project, "r5", {"dice": 0.5777})
        code, output = run(project, "verify", "--dry-run")
        assert code == OK
        assert "would check" in output
        assert json.loads(baseline.read_text(encoding="utf-8")) == {"dice": 0.5777}

    def test_a_manifest_with_no_experiments_cannot_verify(self, project: Path) -> None:
        manifest_for(project)
        code, output = run(project, "verify")
        assert code == CANNOT_CHECK
        assert "no experiments" in output


class TestStaleOutputs:
    """An experiment that stops writing must not pass by leaving the old file."""

    def test_clearing_is_what_catches_a_silent_non_writer(self, project: Path) -> None:
        target = project / "results" / "a.json"
        target.write_text("committed", encoding="utf-8")
        with preserved([target], project / "backup", clear=True):
            assert not target.exists(), "the stale file must be gone while running"
        assert target.read_text(encoding="utf-8") == "committed"

    def test_preserving_without_clearing_leaves_the_file_in_place(self, project: Path) -> None:
        target = project / "results" / "a.json"
        target.write_text("committed", encoding="utf-8")
        with preserved([target], project / "backup"):
            assert target.exists()


class TestPerExperimentIgnores:
    """Timings measure the machine, so they are excluded per experiment."""

    def declare(self, project: Path, name: str, payload: dict, ignore: str) -> None:
        command = write_experiment(project, name, payload)
        manifest_for(
            project,
            experiments=(
                f'[[experiment]]\nname = "{name}"\ncommand = {command}\n'
                f'produces = "results/{name}.json"\ntags = ["fast"]\n'
                f"ignore_paths = {ignore}\n"
            ),
        )

    def test_an_ignored_path_does_not_fail_the_run(self, project: Path) -> None:
        self.declare(project, "t", {"ms": 41.0, "refusals": 5}, '["ms"]')
        committed(project, "t", {"ms": 17.3, "refusals": 5})
        code, output = run(project, "verify")
        assert code == OK, output

    def test_everything_else_is_still_compared(self, project: Path) -> None:
        # The point of excluding by path rather than dropping the experiment:
        # the fields that are properties of the model still have to hold.
        self.declare(project, "t", {"ms": 41.0, "refusals": 5}, '["ms"]')
        committed(project, "t", {"ms": 17.3, "refusals": 4})
        code, output = run(project, "verify")
        assert code == DISAGREED
        assert "refusals" in output

    def test_one_experiments_exclusions_do_not_reach_another(self, project: Path) -> None:
        first = write_experiment(project, "t1", {"ms": 41.0})
        second = write_experiment(project, "t2", {"ms": 41.0})
        manifest_for(
            project,
            experiments=(
                f'[[experiment]]\nname = "t1"\ncommand = {first}\n'
                'produces = "results/t1.json"\ntags = ["fast"]\n'
                'ignore_paths = ["ms"]\n\n'
                f'[[experiment]]\nname = "t2"\ncommand = {second}\n'
                'produces = "results/t2.json"\ntags = ["fast"]\n'
            ),
        )
        committed(project, "t1", {"ms": 17.3})
        committed(project, "t2", {"ms": 17.3})
        code, output = run(project, "verify")
        assert code == DISAGREED
        assert "t2" in output
        assert "t1: " not in output
