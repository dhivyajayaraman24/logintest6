"""FastAPI application entrypoint for preview liveness checks."""

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="logintest3 API")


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
