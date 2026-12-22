"""Centralised error handling.

Clients receive a stable shape with a correlation id. They never receive a
stack trace, a filesystem path or an internal exception message — those go to
the log, keyed by the same correlation id.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.logging_setup import correlation_id
from app.schemas.common import ErrorDetail, ErrorResponse

log = logging.getLogger(__name__)

_INTERNAL_ERROR_MESSAGE = (
    "An internal error occurred. The correlation id identifies it in the log."
)


class QDTError(Exception):
    """Base class for errors this application raises deliberately."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "qdt_error"

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


class NotFoundError(QDTError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class UnsupportedMediaError(QDTError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    code = "unsupported_media"


class AdapterUnavailableError(QDTError):
    """A real adapter was requested but its model or dependency is absent.

    Raised rather than silently falling back to a fake: a caller must never be
    unable to tell whether it is talking to a model or to a fixture.
    """

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "adapter_unavailable"


def _response(status_code: int, body: ErrorResponse) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(QDTError)
    async def _handle_qdt(_: Request, exc: QDTError) -> JSONResponse:
        cid = correlation_id.get()
        log.warning("%s: %s", exc.code, exc.message, extra={"code": exc.code})
        return _response(
            exc.status_code,
            ErrorResponse(
                error=exc.message,
                detail=[ErrorDetail(code=exc.code, message=exc.message, field=exc.field)],
                correlation_id=cid,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        cid = correlation_id.get()
        details = [
            ErrorDetail(
                code="invalid_field",
                message=str(error.get("msg", "invalid value")),
                field=".".join(str(part) for part in error.get("loc", ()) if part != "body")
                or None,
            )
            for error in exc.errors()
        ]
        log.info("request validation failed", extra={"field_count": len(details)})
        return _response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            ErrorResponse(
                error="The request body did not validate.",
                detail=details,
                correlation_id=cid,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        cid = correlation_id.get()
        return _response(
            exc.status_code,
            ErrorResponse(
                error=str(exc.detail),
                detail=[ErrorDetail(code=f"http_{exc.status_code}", message=str(exc.detail))],
                correlation_id=cid,
            ),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        cid = correlation_id.get()
        # The detail goes to the log, never to the client.
        log.exception("unhandled exception: %s", type(exc).__name__)
        return _response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            ErrorResponse(
                error=_INTERNAL_ERROR_MESSAGE,
                detail=[],
                correlation_id=cid,
            ),
        )
