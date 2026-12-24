"""Application configuration.

Everything is read from the environment or a local `.env`; nothing is hard-coded
and the application requires no secrets. See `.env.example` at the repository
root for the full list.
"""

from __future__ import annotations

import subprocess
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class AdapterSet(StrEnum):
    """Which implementations back the scientific modules."""

    FAKE = "fake"
    """Fixture-backed. Every value produced is labelled SYNTHETIC."""

    REAL = "real"
    """Actual models and simulations."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="QDT_",
        env_file=(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Paths ---------------------------------------------------------------
    data_root: Path = Field(
        default=Path("D:/qdt"),
        description="Datasets, run outputs and model artefacts. Kept off C: (ADR-0003).",
    )
    db_url: str | None = Field(
        default=None,
        description="Defaults to sqlite in data_root when unset.",
    )
    model_dir: Path | None = None

    #: Which trained artefacts to serve. Named rather than hardcoded so a
    #: retrained model can be put in front of the application, and taken back
    #: out, without a code change (ADR-0055). The classifier is calibrated on
    #: the segmenter's own predicted masks, so these two move together: serving
    #: a v2 segmenter behind a v1 classifier shifts the classifier's input
    #: distribution without any error being raised.
    #:
    #: Back on v1 as of ADR-0057. v2 was served briefly and withdrawn: it beat
    #: v1 on held-out BUSI and lost to it on another centre's scans, which is
    #: the measurement that decides this. The mechanism that made the swap
    #: reversible is the reason that cost one line rather than a retraining.
    segmenter_name: str = "unet_busi_v1.onnx"
    classifier_name: str = "dendritic_rules_v1.npz"

    # --- Adapters ------------------------------------------------------------
    adapters: AdapterSet = AdapterSet.FAKE

    # --- Rendering -----------------------------------------------------------
    max_triangles: int = Field(
        default=8_000,
        ge=100,
        description="Lowered from the blueprint's 15,000 for Intel HD 4600 (ADR-0001).",
    )

    max_upload_bytes: int = Field(
        default=8 * 1024 * 1024,
        ge=1024,
        description=(
            "Largest accepted upload. A BUSI scan is well under 1 MB; the cap is "
            "generous for that and still small enough that a request cannot "
            "exhaust memory on the 3.69 GB machine this targets."
        ),
    )
    max_image_pixels: int = Field(
        default=4096 * 4096,
        ge=1024,
        description=(
            "Largest accepted decoded image, in pixels. A small file can decode "
            "to an enormous bitmap, so the byte cap alone does not bound memory."
        ),
    )

    # --- Server --------------------------------------------------------------
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = "INFO"
    log_json: bool = Field(
        default=False,
        description="Structured JSON logs. Off by default so local output stays readable.",
    )
    cors_origins: str = "http://localhost:5173"

    # --- Reproducibility -----------------------------------------------------
    seed: int = 20261222

    @field_validator("log_level")
    @classmethod
    def _upper(cls, value: str) -> str:
        allowed = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}
        upper = value.upper()
        if upper not in allowed:
            msg = f"log_level must be one of {sorted(allowed)}, got {value!r}"
            raise ValueError(msg)
        return upper

    @property
    def resolved_db_url(self) -> str:
        if self.db_url:
            return self.db_url
        return f"sqlite:///{(self.data_root / 'qdt.sqlite').as_posix()}"

    @property
    def resolved_model_dir(self) -> Path:
        return self.model_dir or (self.data_root / "models")

    @property
    def runs_dir(self) -> Path:
        return self.data_root / "runs"

    @property
    def results_dir(self) -> Path:
        """Where recorded experiment results live.

        Part of the repository, not of `data_root`: these are checked-in
        evidence for the figures the API serves, not user data.
        """
        return REPO_ROOT / "experiments" / "results"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached settings. Call `get_settings.cache_clear()` in tests."""
    return Settings()


@lru_cache
def git_sha() -> str:
    """Current commit, or 'unknown' outside a repository.

    Read-only: this project never performs a Git write operation (CLAUDE.md
    section 3). At the time of writing the repository has not been initialised,
    so 'unknown' is the expected value.
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],  # noqa: S607
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if result.returncode != 0:
        return "unknown"
    return result.stdout.strip() or "unknown"


APP_VERSION = "0.2.0"
