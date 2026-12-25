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

"""What the manifest accepts, and what it refuses to guess at."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import manifest_for

from reprodiff import manifest as manifest_module
from reprodiff.manifest import ManifestError


def experiment(**fields: str) -> str:
    """One [[experiment]] table, written as TOML."""
    body = "".join(f"{key} = {value}\n" for key, value in fields.items())
    return f"[[experiment]]\n{body}"


def load(project: Path, **kwargs: str) -> manifest_module.Manifest:
    return manifest_module.load(manifest_for(project, **kwargs))


class TestExperiments:
    def test_a_command_written_as_a_string_is_split(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=experiment(
                name='"a"',
                command='"python run.py --seed 7"',
                produces='"results/a.json"',
            ),
        )
        assert loaded.experiments[0].command == ("python", "run.py", "--seed", "7")

    def test_a_command_written_as_a_list_is_taken_as_given(self, project: Path) -> None:
        # The form to use when an argument contains spaces.
        loaded = load(
            project,
            experiments=experiment(
                name='"a"',
                command='["python", "run.py", "--out", "a b.json"]',
                produces='"results/a.json"',
            ),
        )
        assert loaded.experiments[0].command[-1] == "a b.json"

    def test_one_produced_file_may_be_written_without_a_list(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=experiment(name='"a"', command='"x"', produces='"results/a.json"'),
        )
        assert loaded.experiments[0].produces == (Path("results/a.json"),)

    def test_several_produced_files_are_all_kept(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=experiment(
                name='"a"',
                command='"x"',
                produces='["r/a.json", "r/b.json"]',
            ),
        )
        assert len(loaded.experiments[0].produces) == 2

    def test_tags_select_experiments(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=(
                experiment(name='"quick"', command='"x"', produces='"a"', tags='["fast"]')
                + experiment(name='"slow"', command='"y"', produces='"b"', tags='["full"]')
            ),
        )
        assert [e.name for e in loaded.select("fast")] == ["quick"]
        assert len(loaded.select(None)) == 2

    def test_the_known_tags_are_reported_for_error_messages(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=experiment(
                name='"a"',
                command='"x"',
                produces='"a"',
                tags='["fast", "ci"]',
            ),
        )
        assert loaded.known_tags() == ("ci", "fast")


class TestRefusals:
    """A manifest that is wrong must say so, not be interpreted generously."""

    def test_a_missing_file_is_an_error_not_an_empty_manifest(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="cannot read"):
            manifest_module.load(project / "absent.toml")

    def test_invalid_toml_names_the_file(self, project: Path) -> None:
        path = project / "reprodiff.toml"
        path.write_text("[reprodiff\n", encoding="utf-8")
        with pytest.raises(ManifestError, match="not valid TOML"):
            manifest_module.load(path)

    def test_an_experiment_without_a_command_is_refused(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="command"):
            load(project, experiments='[[experiment]]\nname = "a"\nproduces = "a"\n')

    def test_an_experiment_without_produces_is_refused(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="produces"):
            load(project, experiments='[[experiment]]\nname = "a"\ncommand = "x"\n')

    def test_an_experiment_without_a_name_is_refused(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="name"):
            load(project, experiments='[[experiment]]\ncommand = "x"\nproduces = "a"\n')

    def test_an_empty_command_is_refused(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="empty"):
            load(
                project,
                experiments=experiment(name='"a"', command='""', produces='"a"'),
            )

    def test_two_experiments_may_not_share_a_name(self, project: Path) -> None:
        # Otherwise --only and the backup directories are ambiguous.
        with pytest.raises(ManifestError, match="duplicate"):
            load(
                project,
                experiments=(
                    '[[experiment]]\nname = "a"\ncommand = "x"\nproduces = "p"\n'
                    '[[experiment]]\nname = "a"\ncommand = "y"\nproduces = "q"\n'
                ),
            )

    def test_a_negative_tolerance_is_refused(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="negative"):
            load(project, settings="tolerance = -1\n")

    def test_a_tolerance_that_is_not_a_number_is_refused(self, project: Path) -> None:
        with pytest.raises(ManifestError, match="must be a number"):
            load(project, settings='tolerance = "tight"\n')

    def test_a_boolean_tolerance_is_refused(self, project: Path) -> None:
        # `true` is an int in Python; it must not become a tolerance of 1.
        with pytest.raises(ManifestError, match="must be a number"):
            load(project, settings="tolerance = true\n")


class TestSettings:
    def test_the_default_tolerance_is_tight(self, project: Path) -> None:
        assert load(project).tolerance == pytest.approx(1e-9)

    def test_ignores_are_read(self, project: Path) -> None:
        loaded = load(
            project,
            settings='ignore = ["wall_clock_s"]\nignore_paths = ["timing.*"]\n',
        )
        assert loaded.ignore_names == frozenset({"wall_clock_s"})
        assert loaded.ignore_paths == ("timing.*",)

    def test_a_single_ignore_may_be_written_without_a_list(self, project: Path) -> None:
        loaded = load(project, settings='ignore = "created_at"\n')
        assert loaded.ignore_names == frozenset({"created_at"})

    def test_the_root_is_the_manifests_own_directory(self, project: Path) -> None:
        # So that every declared path is relative to the project, not the cwd.
        assert load(project).root == project


class TestDiscovery:
    def test_a_manifest_is_found_from_a_subdirectory(self, project: Path) -> None:
        manifest_for(project)
        nested = project / "a" / "b"
        nested.mkdir(parents=True)
        assert manifest_module.find_manifest(nested) == project / "reprodiff.toml"

    def test_the_absence_of_a_manifest_is_an_error(self, project: Path) -> None:
        with pytest.raises(ManifestError, match=r"no reprodiff\.toml"):
            manifest_module.find_manifest(project)


class TestPerExperimentIgnores:
    """A result that cannot reproduce field for field, without weakening the rest."""

    def test_an_experiment_may_declare_its_own_ignored_paths(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=experiment(
                name='"timing"',
                command='["python", "run.py"]',
                produces='"results/timing.json"',
                ignore_paths='["steady_state_ms.*"]',
            ),
        )
        assert loaded.experiments[0].ignore_paths == ("steady_state_ms.*",)

    def test_an_experiment_without_them_ignores_nothing_extra(self, project: Path) -> None:
        loaded = load(
            project,
            experiments=experiment(
                name='"a"',
                command='["python", "run.py"]',
                produces='"results/a.json"',
            ),
        )
        assert loaded.experiments[0].ignore_paths == ()

    def test_a_misspelled_key_is_refused_rather_than_dropped(self, project: Path) -> None:
        # The failure this check exists for: `ignore_paths` on an experiment
        # was silently discarded before the tool supported it, and the
        # experiment reported OK while nothing had been excluded.
        with pytest.raises(ManifestError, match=r"unknown key\(s\): ignore_path"):
            load(
                project,
                experiments=experiment(
                    name='"a"',
                    command='["python", "run.py"]',
                    produces='"results/a.json"',
                    ignore_path='["x"]',
                ),
            )

    def test_a_misspelled_citation_key_is_refused_too(self, project: Path) -> None:
        with pytest.raises(ManifestError, match=r"unknown key\(s\): displays"):
            load(
                project,
                citations=(
                    '[[citation]]\ndocument = "README.md"\nsource = "results/a.json"\n'
                    'path = "dice"\ndisplays = "{:.3f}"\n'
                ),
            )
