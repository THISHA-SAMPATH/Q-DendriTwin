"""A throwaway project for the tests to check."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """An empty project directory with somewhere to put results."""
    (tmp_path / "results").mkdir()
    return tmp_path
