"""The contract test behind ADR-0004.

Every quantitative value crossing the API boundary must carry a provenance
label. This test walks every registered response model and fails if a bare
numeric field slips through. It is the mechanism that keeps the provenance rule
from decaying into a convention nobody follows.
"""

from __future__ import annotations

import types
import typing
from typing import Any

import pytest
from fastapi.routing import APIRoute
from pydantic import BaseModel

from app.main import RESPONSE_MODELS, create_app
from app.schemas.common import BARE_NUMERIC_ALLOWLIST, Provenance, Quantity

NUMERIC = (int, float)


def _unwrap(annotation: Any) -> list[Any]:
    """Flatten Optional, unions, lists, dicts and Annotated into leaf types."""
    origin = typing.get_origin(annotation)
    if origin is None:
        return [annotation]
    if origin in (typing.Union, types.UnionType):
        return [leaf for arg in typing.get_args(annotation) for leaf in _unwrap(arg)]
    if origin is typing.Annotated:
        return _unwrap(typing.get_args(annotation)[0])
    # list[X], dict[K, V], tuple[...] and friends
    return [leaf for arg in typing.get_args(annotation) for leaf in _unwrap(arg)]


def _walk(model: type[BaseModel], seen: set[type], path: str) -> list[str]:
    """Return a description of every bare numeric field reachable from `model`."""
    if model in seen:
        return []
    seen.add(model)

    violations: list[str] = []

    for name, field in model.model_fields.items():
        for leaf in _unwrap(field.annotation):
            if isinstance(leaf, type) and issubclass(leaf, BaseModel):
                if leaf is Quantity:
                    continue  # the whole point: a labelled number
                violations.extend(_walk(leaf, seen, f"{path}.{name}"))
            elif leaf in NUMERIC and not isinstance(leaf, type(None)):
                if name in BARE_NUMERIC_ALLOWLIST:
                    continue
                if isinstance(leaf, type) and issubclass(leaf, bool):
                    continue  # bool is an int subclass; it is not a measurement
                violations.append(
                    f"{path}.{name}: bare {leaf.__name__}. Wrap it in Quantity, or add "
                    f"the field name to BARE_NUMERIC_ALLOWLIST with a reason."
                )

    return violations


@pytest.mark.parametrize("model", RESPONSE_MODELS, ids=lambda m: m.__name__)
def test_no_bare_numeric_fields(model: type[BaseModel]) -> None:
    violations = _walk(model, set(), model.__name__)
    assert not violations, "Unlabelled numeric values in a response model:\n" + "\n".join(
        violations
    )


def test_registry_covers_all_response_models() -> None:
    """A new response model must be added to RESPONSE_MODELS.

    Without this, the contract test above silently stops covering new routes,
    which is the exact failure mode it exists to prevent.
    """
    app = create_app()

    declared: set[type] = set()
    for route in app.routes:
        if isinstance(route, APIRoute) and route.response_model is not None:
            model = route.response_model
            if isinstance(model, type) and issubclass(model, BaseModel):
                declared.add(model)

    # Health and readiness carry no quantities and are exempt by name.
    exempt = {"HealthResponse", "ReadinessResponse"}
    uncovered = {
        model.__name__
        for model in declared
        if model not in RESPONSE_MODELS and model.__name__ not in exempt
    }

    assert not uncovered, (
        f"Response models not listed in app.main.RESPONSE_MODELS: {sorted(uncovered)}. "
        "Add them so the provenance contract test covers them."
    )


def test_quantity_requires_provenance() -> None:
    with pytest.raises(ValueError, match="provenance"):
        Quantity(value=1.0)  # type: ignore[call-arg]


def test_quantity_rejects_unknown_provenance() -> None:
    with pytest.raises(ValueError, match="provenance"):
        Quantity(value=1.0, provenance="guessed")  # type: ignore[arg-type]


def test_quantity_interval_must_be_paired() -> None:
    with pytest.raises(ValueError, match="together"):
        Quantity(value=0.7, provenance=Provenance.DERIVED, ci_low=0.6)


def test_quantity_interval_must_be_ordered() -> None:
    with pytest.raises(ValueError, match="must not exceed"):
        Quantity(value=0.7, provenance=Provenance.DERIVED, ci_low=0.9, ci_high=0.6)


def test_quantity_constructors_set_their_label() -> None:
    assert Quantity.measured(1.0).provenance is Provenance.MEASURED
    assert Quantity.derived(1.0).provenance is Provenance.DERIVED
    assert Quantity.simulated(1.0).provenance is Provenance.SIMULATED
    assert Quantity.synthetic(1.0).provenance is Provenance.SYNTHETIC
    assert Quantity.illustrative(1.0).provenance is Provenance.ILLUSTRATIVE
