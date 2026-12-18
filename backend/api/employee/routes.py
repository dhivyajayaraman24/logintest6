"""Employee page and private data routes."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from api.employee.access import EmployeeAccessDependency

router = APIRouter(tags=["employee"])


class LoginPageSettings(BaseSettings):
    """Environment-backed settings for public login page bootstrap data."""

    model_config = SettingsConfigDict(
        env_prefix="EMPLOYEE_LOGIN_",
        extra="ignore",
    )

    environment: str = "local"
    sample_email: str | None = None
    sample_password: str | None = None
    sample_employee_name: str | None = None
    sample_account_id: str | None = None


class EmployeeDetails(BaseModel):
    """Representative employee details for authorized home rendering."""

    name: str
    email: str | None = None


class EmployeeHomeResponse(BaseModel):
    """Private employee home data served after independent authorization."""

    display_name: str = Field(alias="displayName")
    employee: EmployeeDetails


@router.get(
    "/login",
    response_class=HTMLResponse,
    summary="Serve the public employee login document",
)
def get_login() -> Response:
    """Serve login HTML with sample credentials only in confirmed test."""
    html = _frontend_index_html()
    bootstrap = _login_bootstrap()
    if bootstrap is not None:
        html = html.replace(
            "</body>",
            f"{_bootstrap_script(bootstrap)}</body>",
        )
    return HTMLResponse(
        html,
        headers={"Cache-Control": "no-store"},
    )


@router.get(
    "/employee",
    response_class=HTMLResponse,
    summary="Serve the private employee home document",
)
def get_employee_home_document(
    employee: EmployeeAccessDependency,
) -> Response:
    """Serve the React employee home document after authorization."""
    return HTMLResponse(
        _frontend_index_html(),
        headers={
            "Cache-Control": "no-store",
            "X-Employee-Account": employee.provider_account_id,
        },
    )


@router.get(
    "/api/employee/home",
    response_model=EmployeeHomeResponse,
    response_model_by_alias=True,
    summary="Read authorized employee home data",
)
async def get_employee_home_data(
    employee: EmployeeAccessDependency,
    response: Response,
) -> EmployeeHomeResponse:
    """Return private home data after independent authorization."""
    response.headers["Cache-Control"] = "no-store"
    details = _employee_details(employee.provider_account_id)
    return EmployeeHomeResponse(
        displayName=details.name,
        employee=details,
    )


def _frontend_index_html() -> str:
    index_path = Path(__file__).resolve().parents[3] / "frontend/index.html"
    return index_path.read_text(encoding="utf-8")


def _login_bootstrap() -> dict[str, dict[str, str]] | None:
    settings = get_login_page_settings()
    if settings.environment.lower() != "test":
        return None
    if settings.sample_email is None or settings.sample_password is None:
        return None
    return {
        "sampleCredentials": {
            "email": settings.sample_email,
            "password": settings.sample_password,
        },
    }


def _employee_details(provider_account_id: str) -> EmployeeDetails:
    settings = get_login_page_settings()
    if (
        settings.environment.lower() == "test"
        and settings.sample_account_id == provider_account_id
        and settings.sample_email is not None
    ):
        return EmployeeDetails(
            name=settings.sample_employee_name or "Sample Employee",
            email=settings.sample_email,
        )
    return EmployeeDetails(name=provider_account_id)


def _bootstrap_script(payload: dict[str, dict[str, str]]) -> str:
    serialized = json.dumps(payload, separators=(",", ":"))
    safe_serialized = serialized.replace("<", "\\u003c")
    return (
        "<script>"
        f"window.__EMPLOYEE_LOGIN_BOOTSTRAP__={safe_serialized};"
        "</script>"
    )


@lru_cache
def get_login_page_settings() -> LoginPageSettings:
    """Load public login-page display settings."""
    return LoginPageSettings()
