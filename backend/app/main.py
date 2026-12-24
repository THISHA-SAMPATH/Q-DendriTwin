"""Application factory.

The web layer knows HTTP and knows nothing about science. Scientific work is
reached through `app.adapters.protocols`, which is what lets this environment
stay at 188 MB with no torch, RDKit or PennyLane installed (ADR-0002).
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.registry import Adapters, build_adapters
from app.config import APP_VERSION, Settings, get_settings, git_sha
from app.db.models import Base
from app.db.session import dispose_engine, init_engine
from app.errors import register_exception_handlers
from app.logging_setup import configure_logging, correlation_id
from app.routers import diagnostics as diagnostics_router
from app.routers import meta as meta_router
from app.routers import screening as screening_router
from app.routers import security as security_router
from app.routers import session as session_router
from app.routers import twin as twin_router
from app.schemas.diagnostics import AnalysisData
from app.schemas.meta import MetaResponse
from app.schemas.screening import BenchmarkData, MoleculeData, ScreeningData
from app.schemas.security import (
    AggregationRoundData,
    KeyRateCurveData,
    ProgressionData,
    QKDSessionData,
)
from app.schemas.session import ReportData
from app.schemas.twin import TwinData

log = logging.getLogger(__name__)

CORRELATION_HEADER = "X-Correlation-ID"

DESCRIPTION = """
Q-DendriTwin API.

**This is a research demonstration, not a medical device.** Nothing here is
clinically validated and no output is a diagnosis. The quantum key distribution
is a software simulation and provides no real cryptographic security.

Every quantitative value in a response carries a `provenance` label: one of
`measured`, `derived`, `simulated`, `synthetic` or `illustrative`. A bare
number in a response body is a contract violation and fails the test suite.
See `/api/meta` for the vocabulary and the honest per-module status.
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = get_settings()
    configure_logging(settings.log_level, as_json=settings.log_json)

    log.info(
        "starting Q-DendriTwin API",
        extra={
            "version": APP_VERSION,
            "git_sha": git_sha(),
            "adapters": settings.adapters.value,
        },
    )

    engine = init_engine(settings)

    # Milestone 2 creates the schema directly. Alembic takes over in Milestone 3,
    # when the first schema change lands and a migration has something to migrate.
    Base.metadata.create_all(engine)

    settings.runs_dir.mkdir(parents=True, exist_ok=True)

    adapters: Adapters = build_adapters(settings)
    app.state.settings = settings
    app.state.adapters = adapters

    if adapters.is_fake:
        log.warning(
            "running with FAKE adapters: every value produced is synthetic and is "
            "labelled as such"
        )

    try:
        yield
    finally:
        log.info("shutting down")
        dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(
        title="Q-DendriTwin",
        description=DESCRIPTION,
        version=APP_VERSION,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", CORRELATION_HEADER],
        expose_headers=[CORRELATION_HEADER],
    )

    @app.middleware("http")
    async def _correlate(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get(CORRELATION_HEADER)
        cid = incoming if incoming and len(incoming) <= 64 else uuid.uuid4().hex[:12]
        token = correlation_id.set(cid)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            correlation_id.reset(token)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        response.headers[CORRELATION_HEADER] = cid
        log.info(
            "%s %s -> %s",
            request.method,
            request.url.path,
            response.status_code,
            extra={"duration_ms": round(elapsed_ms, 2), "correlation_id": cid},
        )
        return response

    register_exception_handlers(app)
    app.include_router(meta_router.router, prefix="/api")
    app.include_router(security_router.router, prefix="/api")
    app.include_router(screening_router.router, prefix="/api")
    app.include_router(diagnostics_router.router, prefix="/api")
    app.include_router(twin_router.router, prefix="/api")
    app.include_router(session_router.router, prefix="/api")

    return app


#: Every response model the contract test must inspect.
#: A new response model that is not listed here is caught by
#: `tests/test_provenance_contract.py::test_registry_covers_all_response_models`.
RESPONSE_MODELS: tuple[type, ...] = (
    MetaResponse,
    QKDSessionData,
    KeyRateCurveData,
    AggregationRoundData,
    ProgressionData,
    ScreeningData,
    BenchmarkData,
    MoleculeData,
    AnalysisData,
    TwinData,
    ReportData,
)

app = create_app()
