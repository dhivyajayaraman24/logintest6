"""FastAPI application entrypoint for preview liveness checks."""

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from api.employee.auth import SIGN_IN_INVALID_REQUEST
from api.employee.auth import router as auth_router

app = FastAPI(title="logintest3 API")
app.include_router(auth_router)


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
