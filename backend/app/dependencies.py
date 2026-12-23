"""Shared FastAPI dependencies."""

from __future__ import annotations

from fastapi import Request

from app.adapters.registry import Adapters


def get_adapters(request: Request) -> Adapters:
    """The adapter set this process was started with.

    Built once in the lifespan and stored on `app.state`, so a request never
    constructs one: building an adapter loads model files, and doing that per
    request would both be slow and make the adapter set able to change mid-run.
    """
    return request.app.state.adapters
