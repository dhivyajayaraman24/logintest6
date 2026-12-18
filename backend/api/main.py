"""FastAPI application entrypoint for preview liveness checks."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

from api.employee.access import (
    ACCESS_UNAVAILABLE,
    SESSION_EXPIRED,
    EmployeeAccessDenied,
)
from api.employee.auth import SIGN_IN_INVALID_REQUEST
from api.employee.auth import router as auth_router
from api.employee.routes import router as employee_router
from api.employee.sessions import get_session_store


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize local runtime resources before serving requests."""
    await get_session_store().initialize()
    yield


app = FastAPI(title="logintest3 API", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(employee_router)


class HealthResponse(BaseModel):
    """Response body for process liveness checks."""

    status: str


@app.get(
    "/api/health",
    response_model=HealthResponse,
    summary="Process liveness check",
)
async def get_health() -> HealthResponse:
    """Return process liveness without auth or storage checks."""
    return HealthResponse(status="ok")


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse | Response:
    """Return sanitized validation errors for the sign-in contract."""
    if request.url.path == "/api/auth/sign-in":
        return JSONResponse(
            {"code": SIGN_IN_INVALID_REQUEST},
            status_code=status.HTTP_400_BAD_REQUEST,
            headers={"Cache-Control": "no-store"},
        )
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(EmployeeAccessDenied)
async def handle_employee_access_denial(
    request: Request,
    exc: EmployeeAccessDenied,
) -> Response:
    """Return no-store denials without exposing private content."""
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            {"code": exc.reason.value},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )

    if exc.reason.value == ACCESS_UNAVAILABLE:
        return HTMLResponse(
            "<!doctype html><title>Access unavailable</title>",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            headers={"Cache-Control": "no-store"},
        )

    redirect_path = "/login"
    if exc.reason.value == SESSION_EXPIRED:
        redirect_path = "/login?notice=session_expired"
    return RedirectResponse(
        redirect_path,
        status_code=status.HTTP_303_SEE_OTHER,
        headers={"Cache-Control": "no-store"},
    )
