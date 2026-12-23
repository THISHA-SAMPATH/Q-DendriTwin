"""The contract test behind ADR-0004.

Every quantitative value crossing the API boundary must carry a provenance
label. This test walks every registered response model and fails if a bare
numeric field slips through. It is the mechanism that keeps the provenance rule
from decaying into a convention nobody follows.
"""

from __future__ import annotations

import types
import typing
from collections.abc import Iterable, Iterator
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


def _api_routes(routes: Iterable[Any]) -> Iterator[APIRoute]:
    """Every APIRoute, however deeply the FastAPI version nests included routers.

    FastAPI 0.168 keeps an included router as a single `_IncludedRouter` entry
    in `app.routes`, holding the real routes on `original_router`, instead of
    flattening them into the parent. A flat scan therefore finds nothing at all
    -- which is how this test came to pass vacuously for four routers, while
    claiming to be the thing that stops the contract test from silently losing
    coverage. Both shapes are followed so that neither a downgrade nor a further
    change to how routers nest reintroduces the hole.
    """
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        nested = getattr(route, "routes", None) or getattr(
            getattr(route, "original_router", None), "routes", None
        )
        if nested:
            yield from _api_routes(nested)


def _payload_models(model: Any) -> set[type[BaseModel]]:
    """The models whose fields the contract cares about, behind any Envelope.

    A route declares `Envelope[AnalysisData]`, and the envelope itself carries no
    quantities -- only `data` and `run` do. What must be registered is the
    payload, so the envelope is unwrapped rather than listed.
    """
    if not (isinstance(model, type) and issubclass(model, BaseModel)):
        return set()
    if "data" not in model.model_fields:
        return {model}
    return {
        leaf
        for leaf in _unwrap(model.model_fields["data"].annotation)
        if isinstance(leaf, type) and issubclass(leaf, BaseModel)
    }


def test_registry_covers_all_response_models() -> None:
    """A new response model must be added to RESPONSE_MODELS.

    Without this, the contract test above silently stops covering new routes,
    which is the exact failure mode it exists to prevent.
    """
    app = create_app()

    declared: set[type] = set()
    for route in _api_routes(app.routes):
        if route.response_model is not None:
            declared |= _payload_models(route.response_model)

    # The guard needs a guard. If route discovery breaks again -- a FastAPI
    # upgrade that nests routers differently, a refactor of create_app -- this
    # test would go back to passing while inspecting nothing.
    assert len(declared) >= len(RESPONSE_MODELS), (
        f"Only {len(declared)} response payloads were discovered from the route "
        f"table but {len(RESPONSE_MODELS)} are registered. Route discovery is "
        "broken, so this test is not checking anything."
    )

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
