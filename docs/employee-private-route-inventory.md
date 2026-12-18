# Employee Private Route Inventory

## ARC-OQ-002 Resolution

The repository currently exposes one React document and one employee data
endpoint for the employee area. There are no alternate static private HTML
copies, private downloads, aliases, or preview catch-all routes in this task's
workspace.

| Path | Method | Surface | Response | Activity Eligibility |
|---|---:|---|---|---|
| `/employee` | `GET` | Private React home document | HTML | Qualifies after successful authorization |
| `/api/employee/home` | `GET` | Private home data | JSON | Qualifies after successful authorization |

## Public Routes

| Path | Method | Surface | Notes |
|---|---:|---|---|
| `/login` | `GET` | Public login document | Test sample bootstrap is injected only when `EMPLOYEE_LOGIN_ENVIRONMENT=test` and sample values are configured. |
| `/api/auth/sign-in` | `POST` | Public sign-in API | Issues the opaque employee session cookie after credential and status checks. |
| `/api/health` | `GET` | Public liveness API | Does not check session storage or identity provider state. |

## Guard Policy

Only successful authorization of real private page or data requests records
qualifying activity. Public assets, login, failed authorization, health checks,
and passive polling or prefetch are not qualifying activity, and no keep-alive
endpoint is introduced.
