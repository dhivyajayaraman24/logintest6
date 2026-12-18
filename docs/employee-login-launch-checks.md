# Employee Login Launch Checks

This checklist records the launch gates for the employee login feature. It is
evidence-oriented: mark each item with the run date, environment, owner, result,
and artifact link before rollout. Do not add numeric latency, throughput, retry,
timeout, or alert targets until the implementation team and IT/platform owners
agree them from representative measurements.

## Automated Contract Evidence

| Evidence | Required result | Source |
|---|---|---|
| Browser sign-in success | Valid enabled employee credentials return `200`, `{"next":"/employee"}`, `Cache-Control: no-store`, and one opaque `__Host-employee_session` cookie. | `backend/tests/test_employee_contracts.py` |
| Credential rejection shape | Unknown email and wrong password return identical `401` `SIGN_IN_REJECTED` responses, issue no cookie, and create no session. | `backend/tests/test_employee_contracts.py` |
| Staff reset sign-in | A fresh sign-in attempt with a staff-reset password succeeds and creates a new session. | `backend/tests/test_employee_contracts.py` |
| Provider denial and failure | Disabled, missing, ambiguous, unavailable, and account-ID-less provider outcomes fail closed and issue no session. | `backend/tests/test_employee_contracts.py` |
| Session boundaries | Idle and absolute expiry are checked at just-before and exact boundaries, and qualifying activity does not extend absolute expiry. | `backend/tests/test_employee_sessions.py` |
| Nonqualifying activity | Public health and login requests do not refresh employee session activity. | `backend/tests/test_employee_sessions.py` |
| Revocation and concurrency | Revoked records do not authorize, and concurrent activity updates remain monotonic. | `backend/tests/test_employee_sessions.py` |
| Unknown private status | Unverifiable account status denies private data without refreshing the session. | `backend/tests/test_employee_sessions.py` |

## Deployed Integration Gates

| Gate | Owner | Evidence to record | Hold rollout when |
|---|---|---|---|
| Provider capability | Internal IT/platform | Supported provider operation names, API or SDK version, server authentication scheme, credential verification behavior, status lookup behavior, and completed-disable visibility. | Any provider capability is unsupported, ambiguous, or unverified. |
| Private route inventory | Implementation team | Final inventory of every private page and data path, including `/employee` and `/api/employee/home`, with direct signed-out denial evidence and no private content or operation. | The inventory is incomplete or any direct private request returns private content/data. |
| Shared sessions | Implementation team and platform | Evidence that sessions are shared across deployed FastAPI instances using the configured application store. | A valid session works only on the creating instance or the store is not shared. |
| Disable next request | Internal IT/platform and implementation team | Separate runs showing next private page denial and next private data denial after a completed provider disable, plus new sign-in rejection. | Any existing session continues to private content after completed disable. |
| Fail closed | Implementation team and platform | Provider interruption and session-store interruption runs for sign-in and private requests. | Dependency failure grants access, creates a session, or reveals dependency details to users. |
| Staff administration | Internal IT/platform | Fresh create and reset attempts using test bindings, plus production account provisioning dry run with production bindings. | Staff cannot create/reset accounts or test and production bindings are not isolated. |
| Sample isolation | Implementation team and platform | Production HTML, assets, and runtime config contain no sample credentials; production rejects sample credentials without a session. | Sample credentials appear in production or authenticate against production. |
| KPI-001 | Implementation team | Signed-out denial evidence for every private page and data endpoint in the inventory. | Any inventoried private route lacks denial evidence. |
| KPI-002 | Implementation team | Valid employee home evidence and separate test sample home evidence with representative data. | Valid employee or sample test account cannot reach the expected home screen. |

## Observability And Operations

Use existing platform logs for sign-in outcomes and the provider audit log for
staff create, reset, and disable changes. Do not log passwords, provider
secrets, session cookies, opaque session identifiers, or credential-bearing
payloads.

Before rollout, instrument and review:

- Sign-in volume, latency, rejection counts, provider failures, and
  session-store failures.
- Private page and data request volume, latency, denial reasons, status lookup
  latency/failure, storage latency/failure, and provider throttling.
- Traces for FastAPI, provider calls, and session storage timing without
  payloads or credentials.
- Representative latency, throughput, failure, slowdown, and throttling
  measurements.
- Agreed timeout/retry budgets, alert thresholds, and alert owner.
- Verified failure and slowdown alerts for sign-in and private access.
- BuildIQ build, lint, unit coverage, and security check status.

## Open Questions And Rollout Rules

Close PRD `OQ-001`, PRD `OQ-002`, and ARD `ARC-OQ-001` through
`ARC-OQ-005` with their listed owners before the applicable milestone. Keep the
current open-question status visible until the owner records a dated answer and
evidence link.

Hold rollout if provider capability, session limits, next-request disable,
complete inventory, environment isolation, sample rejection, shared session
storage, fail-closed behavior, observability ownership, or any other Must check
is unverified or fails.

After acceptance, provision and verify production employee accounts and enable
login for all employees at once. Tell employees where to sign in, whom to
contact for password resets, and that session expiration is automatic with no
manual Sign out action, especially on shared devices.
