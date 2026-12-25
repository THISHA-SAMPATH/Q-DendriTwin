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

"""What the comparison engine must and must not let through."""

from __future__ import annotations

import math

import pytest

from reprodiff.compare import ADDED, CHANGED, LENGTH, MISSING, TYPE, Comparer


@pytest.fixture
def comparer() -> Comparer:
    return Comparer()


class TestAgreement:
    def test_identical_documents_have_no_differences(self, comparer: Comparer) -> None:
        doc = {"dice": 0.5777, "n": 1875, "by_device": [{"name": "GE", "dice": 0.57}]}
        assert comparer.compare(doc, doc) == []

    def test_floating_point_noise_is_absorbed(self, comparer: Comparer) -> None:
        # A different BLAS or core count can move the last bit. That is not a
        # change in the result and must not be reported as one.
        assert comparer.compare({"d": 0.5777}, {"d": 0.5777 + 1e-15}) == []

    def test_an_integer_and_the_same_value_as_a_float_agree(self, comparer: Comparer) -> None:
        # JSON round-trips lose the distinction; the number is what is claimed.
        assert comparer.compare({"n": 1875}, {"n": 1875.0}) == []

    def test_two_runs_that_both_produced_no_number_agree(self, comparer: Comparer) -> None:
        nan = float("nan")
        assert comparer.compare({"d": nan}, {"d": nan}) == []


class TestDisagreement:
    def test_a_changed_figure_is_caught(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"dice": 0.5777}, {"dice": 0.5778})
        assert difference.kind == CHANGED
        assert difference.path == "dice"

    def test_a_change_just_outside_tolerance_is_caught(self, comparer: Comparer) -> None:
        # The guarantee the tolerance makes: 1e-9 relative, and no more.
        assert comparer.compare({"d": 1.0}, {"d": 1.0 + 1e-8}) != []

    def test_a_number_that_became_nan_is_caught(self, comparer: Comparer) -> None:
        assert comparer.compare({"d": 0.5}, {"d": float("nan")}) != []

    def test_a_nan_that_became_a_number_is_caught(self, comparer: Comparer) -> None:
        assert comparer.compare({"d": float("nan")}, {"d": 0.5}) != []

    def test_a_removed_field_is_reported_as_missing(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"a": 1, "b": 2}, {"a": 1})
        assert (difference.kind, difference.path) == (MISSING, "b")

    def test_a_new_field_is_reported_as_added(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"a": 1}, {"a": 1, "b": 2})
        assert (difference.kind, difference.path) == (ADDED, "b")

    def test_a_shorter_list_is_caught_before_its_entries(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"xs": [1, 2, 3]}, {"xs": [1, 2]})
        assert difference.kind == LENGTH
        assert (difference.expected, difference.actual) == (3, 2)

    def test_a_field_that_changed_kind_is_reported_as_such(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"d": "0.5"}, {"d": None})
        assert difference.kind == TYPE


class TestBooleansAreNotNumbers:
    """`True == 1` in Python, so a verdict flipping to a count must not pass."""

    def test_true_does_not_equal_one(self, comparer: Comparer) -> None:
        assert comparer.compare({"supported": True}, {"supported": 1}) != []

    def test_false_does_not_equal_zero(self, comparer: Comparer) -> None:
        assert comparer.compare({"supported": False}, {"supported": 0}) != []

    def test_a_flipped_verdict_is_caught(self, comparer: Comparer) -> None:
        # The field this exists for: pns_supports_the_claim.
        (difference,) = comparer.compare({"claim": False}, {"claim": True})
        assert (difference.expected, difference.actual) == (False, True)

    def test_an_unchanged_verdict_passes(self, comparer: Comparer) -> None:
        assert comparer.compare({"claim": False}, {"claim": False}) == []


class TestNesting:
    def test_a_difference_deep_in_the_tree_carries_its_full_path(
        self, comparer: Comparer
    ) -> None:
        expected = {"by_device": {"toshiba": {"dice": 0.5409}}}
        actual = {"by_device": {"toshiba": {"dice": 0.5410}}}
        (difference,) = comparer.compare(expected, actual)
        assert difference.path == "by_device.toshiba.dice"

    def test_a_difference_inside_a_list_carries_its_index(self, comparer: Comparer) -> None:
        expected = {"strata": [{"rate": 0.063}, {"rate": 0.308}]}
        actual = {"strata": [{"rate": 0.063}, {"rate": 0.309}]}
        (difference,) = comparer.compare(expected, actual)
        assert difference.path == "strata[1].rate"

    def test_every_difference_is_reported_not_just_the_first(self, comparer: Comparer) -> None:
        expected = {"a": 1, "b": 2, "c": 3}
        actual = {"a": 9, "b": 9, "c": 9}
        assert len(comparer.compare(expected, actual)) == 3


class TestExclusions:
    def test_a_name_is_ignored_wherever_it_appears(self) -> None:
        comparer = Comparer(ignore_names={"wall_clock_s"})
        expected = {"wall_clock_s": 26.2, "inner": {"wall_clock_s": 1.0}}
        actual = {"wall_clock_s": 99.9, "inner": {"wall_clock_s": 2.0}}
        assert comparer.compare(expected, actual) == []

    def test_a_path_is_ignored_only_where_it_points(self) -> None:
        # The reason to prefer paths: excluding one timing field cannot
        # silently exclude a result field that happens to share its name.
        comparer = Comparer(ignore_paths=["timing.seconds"])
        assert comparer.compare({"timing": {"seconds": 1}}, {"timing": {"seconds": 2}}) == []
        assert comparer.compare({"decay": {"seconds": 1}}, {"decay": {"seconds": 2}}) != []

    def test_a_path_pattern_may_use_wildcards(self) -> None:
        comparer = Comparer(ignore_paths=["*.elapsed"])
        expected = {"a": {"elapsed": 1}, "b": {"elapsed": 1}}
        actual = {"a": {"elapsed": 5}, "b": {"elapsed": 9}}
        assert comparer.compare(expected, actual) == []

    def test_an_excluded_field_may_be_absent_entirely(self) -> None:
        comparer = Comparer(ignore_names={"created_at"})
        assert comparer.compare({"d": 1, "created_at": "x"}, {"d": 1}) == []

    def test_exclusions_do_not_hide_their_neighbours(self) -> None:
        comparer = Comparer(ignore_names={"wall_clock_s"})
        expected = {"wall_clock_s": 1.0, "dice": 0.5777}
        actual = {"wall_clock_s": 2.0, "dice": 0.5778}
        (difference,) = comparer.compare(expected, actual)
        assert difference.path == "dice"


class TestConfiguration:
    def test_a_looser_tolerance_is_honoured(self) -> None:
        assert Comparer(tolerance=1e-3).compare({"d": 1.0}, {"d": 1.0005}) == []

    def test_a_zero_tolerance_demands_exactness(self) -> None:
        # The smallest difference float64 can hold at 1.0. Writing 1.0 + 1e-16
        # would not do: it rounds back to exactly 1.0, so there is nothing to
        # catch and the test would pass against any tolerance at all.
        nudged = math.nextafter(1.0, 2.0)
        assert nudged != 1.0
        assert Comparer(tolerance=0.0).compare({"d": 1.0}, {"d": nudged}) != []

    def test_a_negative_tolerance_is_refused(self) -> None:
        with pytest.raises(ValueError, match="negative"):
            Comparer(tolerance=-1.0)


class TestReporting:
    def test_a_changed_value_reads_as_a_transition(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"d": 0.5777}, {"d": 0.5778})
        assert str(difference) == "d: 0.5777 -> 0.5778"

    def test_a_missing_field_says_which_side_has_it(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare({"a": 1, "b": 2}, {"a": 1})
        assert "committed" in str(difference)

    def test_a_root_level_difference_is_still_named(self, comparer: Comparer) -> None:
        (difference,) = comparer.compare(1, 2)
        assert str(difference).startswith("<root>")


class TestNonMappingRoots:
    def test_two_bare_numbers_can_be_compared(self, comparer: Comparer) -> None:
        assert comparer.compare(0.5777, 0.5777) == []
        assert comparer.compare(0.5777, 0.5778) != []

    def test_a_document_that_became_a_list_is_caught(self, comparer: Comparer) -> None:
        assert comparer.compare({"a": 1}, [1]) != []

    def test_nan_is_not_special_cased_into_equality_with_anything(
        self, comparer: Comparer
    ) -> None:
        assert math.isnan(float("nan"))
        assert comparer.compare(float("nan"), 0.0) != []
