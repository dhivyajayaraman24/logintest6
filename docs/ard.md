# Architecture Requirements Document (ARD)

## Document Metadata

- **Product/Application:** Employee Login
- **Version:** 1.0

---

## 1. Architecture Summary

Deliver one employee login feature, `FEAT-001`, for a small business. React renders the login and employee screens; FastAPI handles sign-in through the existing managed identity provider and checks access before serving private pages or data. Both run on the existing hosting platform behind one origin. FastAPI stores server-side sessions in the existing application data store and checks authoritative account status on every private request. Test and production use separate identity-provider tenants and data stores, so the test login page can show working sample credentials without granting production access.

## 2. Architecture Drivers

- PRD-FR-001 — Employees sign in with a work email and app-specific password, reach the employee home screen, and have equal access. Designated staff create, reset, and disable accounts outside the app login page.
- PRD-FR-002 — Protect every private page and data request. Enforce both session limits and deny the next private request after account disablement. No manual Sign out in the first release.
- PRD-NFR-001 — Show sample credentials only on the test login page; those credentials must not authenticate in production.
- CON-001 — Reuse the existing email-and-password authentication service.
- CON-002 — No fixed launch date, budget limit, or specific compliance requirement has been identified.

## 3. Architecture Principles

1. Enforce private access on the server and deny it when session validity or account status cannot be verified.
2. Keep sample credentials, identities, sessions, and data isolated from production.
3. Reuse established repository and platform patterns where appropriate.
4. Keep presentation, orchestration, domain, integration, and persistence concerns separated.

## 4. System Context

### 4.1 Actors

- **Employee** — Signs in with an individual work email and app-specific password, then uses the private employee area.
- **Tester** — Uses the credentials displayed on the test login page to access representative sample data.
- **Designated staff member** — Creates accounts, resets passwords, and disables accounts using identity-provider administration outside the app login page.
- **Internal IT or platform team** — Owns identity-provider configuration and designated staff access.

### 4.2 External Systems

| ID | System | Purpose | Interface | Owner |
|---|---|---|---|---|
| EXT-001 | Existing managed identity provider | Credential verification, authoritative account status, staff administration, and account-change audit | Server-side API or SDK; exact provider contracts TBD (ARC-OQ-001) | Internal IT or platform team |
| EXT-002 | Existing application hosting platform | Same-origin routing, secret storage, platform logs, metrics, tracing, and alerts | Platform routing, configuration, and telemetry interfaces | TBD (ARC-OQ-004) |

## 5. Technology Stack

| Layer | Technology | Version/Constraint | Rationale |
|---|---|---|---|
| Frontend | React | Use the repository-supported React stack | Standard frontend technology stack for generated applications. |
| Backend | FastAPI | Use the repository-supported FastAPI stack | Standard backend API technology stack for generated applications. |
| Data | Existing application data store | Retain the deployed engine and version; exact details TBD (ARC-OQ-004) | Reuses existing employee data and shares authoritative sessions across FastAPI instances. |
| Hosting | Existing application hosting platform | Host React and FastAPI behind one HTTPS origin per environment; platform details TBD (ARC-OQ-004) | Reuses hosting and lets FastAPI gate both private page and data requests. |

## 6. Logical Architecture

### 6.1 Components

#### COMP-001 — React Login and Employee UI

- **Responsibility:** Render the login form and employee area; show the designated sample credentials only on the test login page. Provide no registration, password reset, role selector, or manual Sign out action.
- **Inputs:** Work email, app-specific password, environment-specific login page configuration, and authorized employee data.
- **Outputs:** Sign-in and employee data requests, a generic credential error, or the employee home screen.
- **Dependencies:** COMP-002.
- **Repository Area:** `TBD` (ARC-OQ-004).

#### COMP-002 — FastAPI Sign-In and Private Access

- **Responsibility:** Orchestrate sign-in, issue sessions, enforce the access check before serving private pages or data, and read employee data only after authorization succeeds.
- **Inputs:** Login submissions, session cookies, authoritative provider results, and private page or data requests.
- **Outputs:** A session cookie and navigation to the employee home screen, authorized page or data responses, or denials with no private content. Emits sign-in outcomes to platform logs.
- **Dependencies:** COMP-003, COMP-004, EXT-002.
- **Repository Area:** `TBD` (ARC-OQ-004).

#### COMP-003 — Identity Provider Adapter

- **Responsibility:** Use the existing provider's server-side API or SDK for credential verification and authoritative account-status checks. Distinguish rejected credentials from an unavailable or unverifiable provider result internally.
- **Inputs:** Submitted credentials or a provider account identifier.
- **Outputs:** An authenticated account identifier, an authoritative account-status result, or a rejection or dependency failure.
- **Dependencies:** EXT-001, EXT-002.
- **Repository Area:** `TBD` (ARC-OQ-004).

#### COMP-004 — Application Persistence

- **Responsibility:** Store and look up application sessions, track qualifying activity, apply the existing session cleanup policy, and read employee data from its existing store.
- **Inputs:** Session lookups and updates, and authorized employee data queries.
- **Outputs:** Session records or lookup outcomes, and employee data for authorized requests.
- **Dependencies:** Existing application data store, isolated by environment.
- **Repository Area:** `TBD` (ARC-OQ-004).

### 6.2 Data Flow

1. The browser submits the work email and password to FastAPI over same-origin HTTPS. In test only, the login page displays the designated sample credentials.
2. FastAPI sends the credentials to the provider through COMP-003. After successful verification for an enabled employee, FastAPI creates a session in the application data store, issues an opaque session cookie, and sends the employee to the home screen. Failed verification creates no session.
3. For each private page or data request, FastAPI checks the server-side session and both expiration limits, then verifies current account status with the provider before returning private content. Requests with missing or invalid sessions stop before the provider check.
4. If all checks pass, FastAPI records qualifying activity without extending the absolute deadline and serves the requested page or data. If any check fails or status cannot be verified, FastAPI returns no private content.
5. Designated staff administer accounts through the provider. Once a disable operation completes, the next private request from an existing session is denied, and subsequent sign-ins fail.

## 7. Architecture Decisions

### ARD-DEC-001 — Use the Existing Identity Provider

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-FR-002

**Decision**

FastAPI integrates with the existing managed provider through its server-side API or SDK. The provider remains authoritative for credentials and account status. Designated staff administer accounts outside the app, under access managed by internal IT or platform.

**Rationale**

Reuse the existing service and avoid implementing password storage or a second account administration system.

**Consequences**

- Server-side sign-in and the ability to observe a completed disable operation on the next status lookup are unverified release dependencies.

**Alternatives Considered**

- Application-owned credentials and administration — not selected because the approved scope requires reuse of the existing service.

### ARD-DEC-002 — Store Sessions Server-Side

- **Status:** Accepted
- **Related Requirements:** PRD-FR-002

**Decision**

Keep session state in the existing application data store and put only an opaque session identifier in the browser cookie. Enforce expiration after 30 minutes of inactivity or 8 hours after sign-in, whichever comes first. Use the existing data store cleanup policy for expired or revoked records; retain audit events separately. Cleanup does not determine whether a session is accepted.

**Rationale**

A shared server-side record lets every FastAPI instance enforce the same deadlines independently of browser state.

**Consequences**

- Private access depends on the session store. If FastAPI cannot verify the session, it returns no private content.

**Alternatives Considered**

- Shared cache or provider-owned session state — not selected; the existing application data store is the agreed session authority.

### ARD-DEC-003 — Gate Private Pages and Data in FastAPI

- **Status:** Accepted
- **Related Requirements:** PRD-FR-002

**Decision**

Route direct private page requests through FastAPI before serving the React page. Apply the same server-side access rules independently to private data requests. For every private request with a valid session, check the provider's authoritative account status without using cached enabled status as a substitute. Deny access if status cannot be verified.

**Rationale**

A React route guard cannot secure direct requests, and stale account status could allow access after disablement.

**Consequences**

- Provider latency and availability directly affect authenticated private requests. Verify disablement visibility and measure performance before rollout.

**Alternatives Considered**

- Public shell with deferred private rendering — not selected in favor of checking access before serving private pages.
- Synchronized local account status — not selected in favor of a direct authoritative check on each private request.

### ARD-DEC-004 — Isolate Test from Production

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-NFR-001

**Decision**

Use separate identity-provider tenants and application data stores for test and production. Provision the sample account and representative sample data only in test. Display the designated sample email and password on the test login page only.

**Rationale**

A password intentionally displayed on a page must not grant access to production identities, sessions, or data.

**Consequences**

- Environment routing and configuration must preserve the isolation. Verify both the working test login and production rejection before rollout.

**Alternatives Considered**

- Separate applications within a shared tenant — not selected in favor of separate tenants and data stores.

### ARD-DEC-005 — Reuse Platform and Provider Operations

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-NFR-001

**Decision**

Use the existing same-origin hosting platform, secret store, encryption controls, and telemetry. Record sign-in outcomes in platform logs and staff changes in provider audit logs. Set performance targets and alert thresholds after measuring representative employee load, before rollout.

**Rationale**

Reuse operational controls already in place and set thresholds from measurements that include the provider dependency.

**Consequences**

- The team must measure both sign-in and private request behavior, then confirm targets and alert ownership before launch.

**Alternatives Considered**

- Provider health notifications alone — not selected because they do not show the latency and failures employees see in the application.

## 8. API and Integration Architecture

### ARD-API-001 — Browser Sign-In

- **Type:** REST
- **Operation/Topic:** `POST` to the sign-in endpoint; exact route TBD (ARC-OQ-002).
- **Provider:** COMP-002.
- **Consumers:** COMP-001 in the employee or tester browser.
- **Authentication:** Work email and app-specific password verified through EXT-001; no preexisting employee session required.
- **Versioning:** Follow repository conventions (assumption); confirm under ARC-OQ-002.

**Request/Input Contract**

A same-origin HTTPS submission carrying the work email and app-specific password in the request body, not in the URL.

**Response/Output Contract**

Success sets the opaque session cookie and initiates navigation to the employee home screen. Failure issues no session and reveals no private content.

**Error Handling**

Use the same generic response for unknown email and incorrect password (assumption carried from the PRD). Treat provider or session-store failures as sign-in failures without exposing dependency details. Do not automatically replay credential submissions; the employee may retry. A successful submission may create a new session and is not treated as idempotent (assumption).

### ARD-API-002 — Private Pages and Data

- **Type:** REST for data endpoints; HTTPS page delivery for private React routes.
- **Operation/Topic:** `GET` for direct private pages; private data methods and exact paths follow the inventory in ARC-OQ-002.
- **Provider:** COMP-002.
- **Consumers:** Employee browser and COMP-001.
- **Authentication:** Opaque session cookie, valid server-side session, and authoritative enabled status for the employee account.
- **Versioning:** Preserve existing route and version conventions (assumption); confirm under ARC-OQ-002.

**Request/Input Contract**

A private page or data request, the session cookie, and any parameters defined by the existing endpoint.

**Response/Output Contract**

Serve the requested private page or data only after server-side authorization. A denied response contains no private content or data.

**Error Handling**

Distinguish invalid sessions and disabled accounts from dependency failures internally. Fail closed on both. Exact browser and API denial responses follow repository conventions (assumption; ARC-OQ-002). Preserve existing endpoint retry and idempotency semantics; an access denial must not execute the requested private operation.

### ARD-API-003 — Managed Identity Provider Integration

- **Type:** Server-side API or SDK; exact transport TBD (ARC-OQ-001).
- **Operation/Topic:** Credential verification and authoritative account-status lookup; exact methods or paths TBD (ARC-OQ-001).
- **Provider:** EXT-001.
- **Consumers:** COMP-003.
- **Authentication:** Provider-supported server authentication using environment-specific configuration; exact scheme TBD (ARC-OQ-001).
- **Versioning:** Use the supported provider API or SDK version; exact version TBD (ARC-OQ-001).

**Request/Input Contract**

Work email and password for verification; provider account identifier for a status lookup in the configured environment tenant.

**Response/Output Contract**

Credential verification identifies the authenticated employee account or rejects the submission. A status lookup must distinguish an enabled account from disabled, missing, or unverifiable status and reflect a completed disable operation on the next lookup.

**Error Handling**

Do not infer enabled status after a timeout, ambiguous response, or provider error. Treat status lookup as read-only; bounded timeout and retry behavior is TBD (ARC-OQ-003). Do not automatically replay credential submissions.

## 9. Data Architecture

### DATA-001 — Employee Identity and Account Status

- **Purpose:** Authenticate individual employees and identify whether the account is enabled.
- **System of Record:** EXT-001, separately in each environment's tenant.
- **Classification:** Existing classification for account records; exact label TBD (ARC-OQ-005). Passwords are Restricted.
- **Retention:** Existing identity-provider account policy; policy details TBD (ARC-OQ-005). The app does not persist passwords.
- **Key Relationships:** The provider account identifier links an employee identity to its application sessions.

### DATA-002 — Browser Session

- **Purpose:** Validate the browser session and enforce idle and absolute expiration across FastAPI instances.
- **System of Record:** Existing application data store in the corresponding environment.
- **Classification:** Restricted for session credentials; apply existing classification to other session fields, with labels TBD (ARC-OQ-005).
- **Retention:** Remove expired or revoked records under the existing cleanup policy; policy details TBD (ARC-OQ-005). Audit retention is separate.
- **Key Relationships:** Each session references one provider account and records sign-in time and last qualifying activity. The cookie presents the opaque session identifier.

### DATA-003 — Private Employee Data

- **Purpose:** Supply the existing employee area and its data endpoints.
- **System of Record:** Existing application data store. Test uses its separate store with representative sample data.
- **Classification:** Keep existing classifications; exact labels TBD (ARC-OQ-005).
- **Retention:** Keep existing retention policies; policy details TBD (ARC-OQ-005).
- **Key Relationships:** Private reads depend on a valid session for an enabled employee; all employees have equal application access.

### DATA-004 — Audit Events

- **Purpose:** Record sign-in outcomes and staff account changes separately from session state.
- **System of Record:** Existing platform logs for sign-in outcomes; managed identity-provider audit log for account administration.
- **Classification:** Keep existing audit classifications; exact labels TBD (ARC-OQ-005).
- **Retention:** Keep existing platform and provider audit retention policies; policy details TBD (ARC-OQ-005).
- **Key Relationships:** Events describe sign-in outcomes or provider administration actions without retaining passwords or session credentials.

### Data Migration

- **Required:** No.
- **Approach:** No existing employee data moves. Provision and verify real employee accounts in the existing production identity service, create the session storage in the existing application data store, and provision the sample account and data only in test.

## 10. Security Architecture

### ARD-SEC-001 — Server-Enforced Private Access

- **Related Requirements:** PRD-FR-001, PRD-FR-002

The implementation must:

- Use the provider to verify credentials and FastAPI to authorize every private page and data request. Grant the same application access to all enabled employees.
- Use an opaque session cookie with `Secure`, `HttpOnly`, and a same-origin-appropriate `SameSite` policy (assumption). Enforce both session deadlines server-side and deny access if account status cannot be verified or is not enabled.
- Keep authenticated private responses out of shared caches (assumption), and prevent public hosting routes from bypassing the private page check.

The implementation must not:

- Trust a browser-only guard, cached enabled status, or cookie presence alone as authorization.
- Persist submitted passwords in the application or put passwords, provider secrets, or session credentials in telemetry.

### ARD-SEC-002 — Test Credential Isolation

- **Related Requirements:** PRD-FR-001, PRD-NFR-001

The implementation must:

- Display only the designated sample email and password, only on the test login page, and verify that the sample account opens the test employee home screen with representative sample data.
- Use separate tenants and application data stores, with production bound to production configuration.

The implementation must not:

- Render real employee credentials as examples or ship test credentials in production frontend assets or configuration responses.
- Allow the sample account to authenticate in production or grant it access to production data.

### Security Controls

- **Authentication:** Existing managed identity provider via FastAPI; server-side session state and an opaque cookie for browser requests.
- **Authorization:** Shared FastAPI access check for every private page and data endpoint. The staff administration function lives in the provider, not in a distinct employee application role.
- **Secrets Management:** Use the existing platform secret store for provider secrets and separate configuration by environment.
- **Encryption:** Use HTTPS for browser and provider traffic and the existing application data store's encryption at rest.
- **Audit Logging:** Record sign-in outcomes in existing platform logs and staff create, reset, and disable actions in provider audit logs. Keep existing classification and retention policies.
- **Dependency/CVE Scanning:** Enforced by BuildIQ's build checks
- **SBOM:** Not in scope for now

No specific compliance requirement has been identified in the approved PRD or project details.

## 11. Reliability, Performance, and Scalability

### ARD-OPS-001 — Access and Session Enforcement

- **Target:** Every tested private page and data endpoint denies signed-out access without returning private content. A valid enabled employee can reach the home screen. Access is denied at 30 minutes of inactivity or 8 hours after sign-in, whichever occurs first. After a completed disable operation, the next private request and subsequent sign-in are denied. Unverifiable account status never yields private content.
- **Validation Method:** Exercise every inventoried private page and endpoint without a session. Run a valid sign-in flow and test both expiration boundaries independently, including requests handled by different FastAPI instances where deployed. Complete a provider disable operation during an active session and issue the next private request. Repeat the private request with the provider unavailable and check that no private content is returned.

### ARD-OPS-002 — Sign-In and Private Request Performance

- **Target:** Numeric latency and sustained-load targets for sign-in and private requests, including the provider status lookup, are TBD before rollout (ARC-OQ-003). Agree measurable alert thresholds from the same measurements.
- **Validation Method:** Run a representative employee load test with the provider integration, recording request latency, throughput, failure rates, and provider throttling. Agree targets using the results, then validate both request types against them. Exercise failure and slowdown alerts on the existing platform.

## 12. Observability

- **Logging:** Record sign-in outcomes in platform logs and staff account changes in the provider audit log. Distinguish dependency failures from rejected credentials internally without exposing account existence to users.
- **Metrics:** Use platform metrics for sign-in and private request volume, latency, and failures, including account-status lookup latency and errors.
- **Tracing:** Use existing platform tracing to identify time spent in FastAPI, the data store, and provider calls without collecting credential-bearing payloads.
- **Alerting:** Use existing platform alerts for provider failures and slowdowns affecting sign-in or private access. Thresholds and alert ownership are TBD (ARC-OQ-003).
- **Sensitive Data Restrictions:** Exclude passwords, provider secrets, and session cookies or identifiers from logs, traces, and metric labels. Apply existing handling rules for employee identifiers.

## 13. Deployment Architecture

- **Environments:** Test and production are confirmed, with separate provider tenants and data stores. Additional development or staging environments are TBD (ARC-OQ-004).
- **Deployment Model:** Host React and FastAPI on the existing platform behind one HTTPS origin per environment. Route private pages and data through FastAPI. Enable login for all employees at once after launch validation passes.
- **Configuration Management:** Use the platform secret store and environment-specific tenant and data-store configuration. Enable sample credential display only in test and verify production does not serve it.
- **Rollback:** Not in scope for now
- **Infrastructure as Code:** Not in scope for now

## 14. Testing Architecture

Required test levels:

- Unit tests — verify session deadline calculations, non-sliding absolute expiration, and denial when account status is missing or unverifiable.
- Integration tests — verify session persistence across FastAPI instances, provider credential verification, and next-request blocking after a completed disable operation.
- Contract tests — verify provider sign-in and status response semantics, including unavailable or ambiguous results, and the browser-facing success and denial contracts.
- End-to-end tests — verify successful employee login, equal access for two enabled employees, staff account creation and password reset, and test login with visible sample credentials and representative data. Confirm there are no registration, password-reset, or manual Sign out controls in the employee login flow.
- Security tests — check every inventoried private page and data endpoint for signed-out denial, verify generic credential rejection, and confirm production neither displays nor accepts sample credentials.
- Performance tests, where applicable — measure and validate sign-in and private access under representative employee load as specified in ARD-OPS-002.

Minimum quality expectations:

- **Coverage Threshold:** Enforced by BuildIQ's build checks
- **Blocking Security Severity:** Enforced by BuildIQ's build checks
- **Required Build/Lint Checks:** Enforced by BuildIQ's build checks

## 15. Architecture Constraints

- ARC-CON-001 — The implementation must follow the mandated technology stack in Section 5: React for the frontend and FastAPI for the backend.
- ARC-CON-002 — Reuse the existing managed email-and-password authentication service (CON-001).
- ARC-CON-003 — Use the existing hosting platform behind one origin per environment and retain the existing employee data store without migrating employee data.
- ARC-CON-004 — Test and production must use separate provider tenants and application data stores. Sample credentials are visible only on the test login page.
- ARC-CON-005 — The first release has one employee access level and excludes customer login, self-service registration and password reset, and manual Sign out.
- ARC-CON-006 — No fixed launch date, budget limit, or specific compliance requirement has been identified (CON-002).

## 16. Risks and Trade-offs

| ID | Risk/Trade-off | Impact | Mitigation |
|---|---|---|---|
| ARC-RISK-001 | The provider's credential API or account-status behavior does not meet the required contract. | Valid sign-in could fail or a completed disable operation could leave an existing session able to access private content. | Verify both with the actual provider. Do not roll out if either capability fails the required behavior. |
| ARC-RISK-002 | Each otherwise valid private request depends on the provider and session store. | Latency, throttling, or an outage can slow or deny legitimate access. | Fail closed, measure representative load, and set platform alerts and request budgets before rollout. |
| ARC-RISK-003 | An active session is left unattended on a shared device, with no Sign out action. | Another person could use the session until it expires. | Enforce both expiration limits and tell employees that sessions end automatically without a manual Sign out action. |
| ARC-RISK-004 | Environment configuration exposes the sample credentials in production or connects production to the wrong tenant or store. | Test identities could be exposed in production or isolation could fail. | Use separate tenants and stores and verify production configuration, absence of sample credentials, and rejection of the test account before rollout. |

## 17. Open Architecture Questions

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| ARC-OQ-001 | Which provider API or SDK operations, version, and server authentication scheme will be used? Do they support server-side password verification and expose a completed disable operation on the next status lookup? | Internal IT or platform team | Open | Before committing to the provider integration; verify before rollout |
| ARC-OQ-002 | What is the complete private page and data endpoint inventory, including route names and contract/version conventions? Which requests count as activity for the idle timeout, and what denial responses should browser and API callers receive? | Implementation team (assumption) | Open | Before implementation of route guards and launch validation |
| ARC-OQ-003 | What representative employee load, latency and capacity targets, provider timeout and retry budgets, and alert thresholds should apply? Who handles alerts? | Implementation team and internal IT or platform team (joint ownership assumption) | Open | Before rollout, after representative load measurement |
| ARC-OQ-004 | What are the repository component paths, deployed data-store engine and version, hosting platform details and owner, and any additional development or staging environments? | Implementation team and internal IT or platform team (joint ownership assumption) | Open | Before implementation and environment configuration |
| ARC-OQ-005 | Which existing classification labels and retention policies apply to employee and identity records, session metadata and cleanup, and platform and provider audit events? | Internal IT or platform team (policy confirmation owner assumption) | Open | Before rollout |

## 18. Feature Mapping

| Feature | Relevant Components | Decision IDs | Interface IDs | Security IDs |
|---|---|---|---|---|
| FEAT-001 | COMP-001, COMP-002, COMP-003, COMP-004 | ARD-DEC-001, ARD-DEC-002, ARD-DEC-003, ARD-DEC-004, ARD-DEC-005 | ARD-API-001, ARD-API-002, ARD-API-003 | ARD-SEC-001, ARD-SEC-002 |