# DC Tennis Connect — Frontend Architecture

## Current baseline — Phase 9 Exercise 9G (2026-12-17)

Implementation snapshot: `7cd27ca607857d081738027425fbc51d8648b85b`, branch `feature/real-court-data`. Python 3.14.4; PostgreSQL 17; Alembic head `97e9fa1b8428`. Local functional MVP accepted: 937 regression tests and 7/7 browser checks passed (owner-reported). Final documentation commit and merge are pending.

Security remediation is deferred, not resolved or formally risk accepted. See `docs/runbooks/security-findings.md` and `docs/security/security-policy.md`. Phase 10 targets restricted cloud learning deployment with fictional player data, HTTPS, managed secrets, least privilege and private database networking. Public production security readiness is not established.

The supplied CI inventory shows only `security-ci.yml`, with `RUN_DB_TESTS: "0"`. Separate PostgreSQL CI coverage was previously reported by the owner but is not substantiated by this snapshot. Local database test evidence remains distinct from CI.

The PostgreSQL-backed court directory supports search, public-access filtering, details and fixed-host Google Maps directions. DPR-listed development facilities are not independently verified for access or hours. Approval provenance columns and development seeding/reconciliation tooling exist; production import authorization and actual record counts are not established by this inventory. Unknown official reservation policy remains unknown.

Player registration, login/logout, database-backed sessions, password hashing, CSRF, personal bookings, private-by-default profiles, discovery filters and pagination, match invitations and dashboards are implemented. Match states are pending, accepted, declined, cancelled, completed and expired. Booking association and participant authorization are implemented; cross-service conflict prevention uses shared player locking and transaction checks. Notifications, QR adoption, official reservation integration and native apps remain future work.

Community scheduling is voluntary, not an official reservation or guarantee of occupancy. Logical court units use 60-minute bookings, 30-minute start intervals, a seven-day advance limit and at most three future bookings per player. The assumed daily window is 05:00–20:00 America/New_York, not verified facility hours. Official closures and rules take precedence; players assess daylight and conditions. Authentication, ownership, transactional overlap prevention and cancellation are implemented.

## Route inventory

33 OpenAPI operations include eight HTML routes; four further HTML routes are excluded from the schema. Account and other protected page shells do not themselves establish API authorization; protected data and mutations require server-side authorization. Sensitive page shells use `Cache-Control: no-store`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Read Root |
| GET | `/auth/csrf` | Get Csrf Token |
| POST | `/auth/login` | Login |
| POST | `/auth/logout` | Logout |
| GET | `/auth/me` | Get My Account |
| POST | `/auth/register` | Register |
| POST | `/bookings/` | Create Community Booking |
| GET | `/bookings/me` | Get My Bookings |
| DELETE | `/bookings/{booking_id}` | Cancel Community Booking |
| GET | `/courts/` | List Courts |
| GET | `/courts/{court_id}` | Get Court |
| GET | `/courts/{court_id}/schedule` | Get Court Schedule |
| GET | `/courts/{court_id}/units` | Get Court Units |
| GET | `/health` | Health Check |
| POST | `/matches/` | Create Invitation |
| GET | `/matches/me` | Read My Matches |
| GET | `/matches/{match_id}` | Read Match |
| POST | `/matches/{match_id}/accept` | Accept Invitation |
| PUT | `/matches/{match_id}/booking` | Update Match Booking |
| POST | `/matches/{match_id}/cancel` | Cancel Invitation |
| POST | `/matches/{match_id}/decline` | Decline Invitation |
| GET | `/players/discover` | Search Players |
| GET | `/players/me/profile` | Read My Profile |
| PUT | `/players/me/profile` | Update My Profile |
| GET | `/players/{target_player_id}/profile` | Read Player Profile |
| GET | `/web` | Homepage |
| GET | `/web/account` | Account Page |
| GET | `/web/bookings` | Personal Bookings Page |
| GET | `/web/courts` | Court Directory |
| GET | `/web/courts/{court_id}` | Court Detail |
| GET | `/web/courts/{court_id}/schedule` | Court Schedule Page |
| GET | `/web/login` | Login Page |
| GET | `/web/register` | Registration Page |
| GET | `/web/profile` | Profile page (excluded from OpenAPI) |
| GET | `/web/players` | Discovery page (excluded from OpenAPI) |
| GET | `/web/matches/invite` | Invitation page (excluded from OpenAPI) |
| GET | `/web/matches` | Match dashboard (excluded from OpenAPI) |

## Assets

`app/templates/` contains home, courts, auth, players and matches templates. `app/static/js/` contains `auth.js`, `scheduling.js`, `players.js`, `matches.js`; CSS includes `styles.css` and corresponding feature styles. Maintain safe text rendering, Jinja2 escaping, CSRF headers and responsive navigation. Browser verification covers seven workflows; this is not a full accessibility audit.

## Historical record — superseded baseline

The original document follows for traceability. Its current-state labels and pending tasks describe earlier checkpoints, not current status. General requirements remain applicable unless explicitly superseded above.

> **Phase 8 Exercise 6 current-state review (2026-11-25; source snapshot `21e53c4534bd989ff1df5c7422960b85cd9f30b8`).** The sections below record the implemented Phase 8 state. Older planning/checkpoint sections retained later in this file are historical and must not be read as the current implementation status. This update is prepared for review on `feature/postgresql-court-data`; no merge into `main` is asserted.

## Phase 8 Exercise 6 — Verified implementation and remaining scope

- **Implemented in the supplied repository:** PostgreSQL 17 Docker Compose persistence; SQLAlchemy/Psycopg sessions and ORM; Alembic revisions `70a0a04f5a58` → `b83f1c2d9a60` → `61174a56cf41`; PostgreSQL-backed court service, JSON API and Jinja2 pages; Google Maps directions; DC GIS Layer 9 validation, source-identity comparison, dry-run CLI, approval manifest and test-only import command.
- **Data source evaluation (reported during Exercise 5):** 50 DPR candidate properties, 148 source-reported courts, 49 marked active and one with unknown active status (Oxon Run Park, `DPR_0501`). These are candidate/source counts, **not** imported, verified-open, or physically available courts. The JSON download is local and excluded from the Git archive.
- **Not complete:** real DPR record publication; independently verified access and hours for all candidates; persisted approval evidence and verification timestamps for imported records; cross-source duplicate reconciliation; safe updates and production import authorization; player accounts; voluntary community scheduling and QR-code adoption.
- **Scheduling policy:** Future bookings will be voluntary commitments managed by DC Tennis Connect, independent of official DPR reservation systems. They confer no exclusive right to a court and cannot guarantee occupancy or availability. Unknown official reservation requirements remain `NULL` and display as “Unknown.”
- **Release boundary:** Local development only. Exercise 6 documentation, security verification, PR review and merge remain pending.


> **Project stage:** Phase 7 — Frontend implementation completed and merged into `main`
> **Current milestone:** Phase 8 — Exercise 6 final review
> **Implementation:** Server-rendered FastAPI/Jinja2 frontend using PostgreSQL-backed court service; fictional test fixtures
> **Deployment:** Local development and local Docker/kind verification; not approved for public deployment

## 1. Purpose and Scope

This document describes the **implemented** frontend architecture of DC Tennis Connect and distinguishes it from future functionality. The frontend helps users browse stored tennis court records, search names and addresses, filter public-access courts, view details, and open Google Maps directions.

The application does not reserve courts or verify real-time occupancy. Published hours and availability classifications must not be presented as guarantees that a court is unoccupied. Real DPR candidate records have not yet been published. Player accounts and voluntary community scheduling remain future work.

### Current Phase 8 behavior

`app/web/routes.py` uses the shared court service with SQLAlchemy session injection, while templates remain presentation-only. `/web/courts` supports name/address search and public-only filtering; `/web/courts/{court_id}` displays the court details and a fixed-host Google Maps directions URL. `reservation_required=None` is shown as **Unknown**, not **No**. The UI does not implement bookings, real-time occupancy, or official DPR reservations. An empty court directory is possible before approved real data is imported.

## 2. Technology Stack and Principles

| Technology | Current responsibility |
|---|---|
| Python / FastAPI | Application, route handling, parameter validation, and service integration |
| Jinja2 / HTML5 | Server-rendered pages and semantic structure |
| CSS3 | Responsive layout, visual design, and focus styling |
| Pytest / FastAPI TestClient | Web route, rendering, integration, and security regression tests |
| JavaScript | Optional future progressive enhancement; not required by current pages |

Architecture principles:

- Reuse existing API schemas and services rather than duplicating court records or business logic.
- Keep route handling, data retrieval, URL generation, templates, and styling separate.
- Preserve the existing JSON API contracts while introducing HTML routes.
- Prefer native links and forms, accessible semantics, and minimal dependencies.
- Treat external court data and generated navigation links as security-sensitive inputs.
- Make unknown or unverified availability explicit.

## 3. Implemented File Structure

```text
app/
├── main.py
├── api/
│   ├── routes/
│   │   └── courts.py
│   ├── schemas/
│   │   └── court.py
│   └── services/
│       ├── court_service.py
│       ├── maps_service.py
│       └── sample_courts.py
├── web/
│   ├── __init__.py
│   └── routes.py
├── templates/
│   ├── base.html
│   ├── home.html
│   └── courts/
│       ├── index.html
│       └── detail.html
├── static/
│   └── css/
│       └── styles.css
└── tests/
    ├── test_web.py
    ├── test_court_directory_web.py
    ├── test_court_detail_web.py
    ├── test_frontend_accessibility.py
    ├── unit/
    │   └── test_maps_service.py
    └── integration/
        └── test_api.py
```

The accessibility test file reflects Exercise 5 work and should be listed as implemented only after it exists and its tests pass. Additional existing application and test files are omitted from this focused tree. Dedicated `errors/` templates and `static/js/main.js` remain **planned**, not assumed to exist.

## 4. Application Components

| Component | File | Responsibility |
|---|---|---|
| Application entry point | `app/main.py` | Registers routers and mounts `/static` |
| Frontend routes | `app/web/routes.py` | Homepage, court directory, and detail pages |
| Court API | `app/api/routes/courts.py` | Existing JSON endpoints, including `list_courts()` |
| Court service | `app/api/services/court_service.py` | `get_all_courts()`, `get_court_by_id()`, `search_courts()` |
| Court schema | `app/api/schemas/court.py` | Validated court attributes and nested `CourtLocation` |
| Sample data | `app/api/services/sample_courts.py` | Fictional in-memory court records |
| Maps service | `app/api/services/maps_service.py` | `build_google_maps_url(court.location)` |
| Base template | `app/templates/base.html` | Shared layout, navigation, and static asset reference |
| Page templates | `app/templates/home.html`, `app/templates/courts/*.html` | User-facing pages |
| Stylesheet | `app/static/css/styles.css` | Responsive and accessibility-related styles |

The correct address attribute is `court.location.address`, not `court.address`. The frontend uses `search_courts()` from the service layer; the API router's `list_courts()` remains a separate JSON endpoint.

## 5. Routing and Data Flow

| Route | Response | Purpose |
|---|---|---|
| `/web` | HTML | Homepage |
| `/web/courts` | HTML | Searchable, filterable court directory |
| `/web/courts/{court_id}` | HTML | Individual court details and directions |
| `/static/css/styles.css` | CSS | Stylesheet |
| `/courts/` | JSON | Existing court directory API |
| `/health` | JSON | Health endpoint |
| `/docs` | HTML | FastAPI interactive API documentation |

A browser request follows this flow:

1. FastAPI validates the route path and query parameters.
2. The frontend route calls the shared court service; the service reads fictional sample records.
3. For a detail page, the route retrieves the selected court and calls `build_google_maps_url(court.location)`.
4. The route supplies court data and the generated directions URL to Jinja2.
5. Jinja2 renders HTML and the browser requests the local CSS asset.

The frontend does **not** call its own JSON API over HTTP or maintain a duplicate court database. The API and frontend share the same models and services.

## 6. Court Directory and Detail Pages

### Court directory

- Displays the fictional court records currently available through the service layer.
- Supports case-insensitive search across court names and `court.location.address`.
- Supports public-only filtering using `court.public_access`.
- Limits the search query length through FastAPI validation.
- Provides a no-results state and links to individual detail pages.

### Court details

- Displays name, nested address, number of courts, public-access status, availability classification, reservation requirement, and operating hours when present.
- Returns HTTP 404 for unknown court IDs and HTTP 422 for nonnumeric IDs.
- Displays explicit availability disclaimers rather than suggesting real-time occupancy information.
- Generates a Google Maps directions link from the existing Maps service. The optional model field `court.google_maps_url` need not be populated in the fictional records.

Google Maps navigation uses a fixed HTTPS directions endpoint and URL-encoded destination data; no Google Maps API key is needed for this URL-based approach. Fictional destinations may not resolve to real facilities.

## 7. Accessibility and Responsive Design

The frontend uses semantic HTML, native form controls, visible focus styles, and responsive CSS. Phase 7 Exercise 5 includes verification of a skip-navigation link, form labels, heading hierarchy, keyboard navigation, and representative viewport widths (375px, 768px, and 1280px).

Accessibility remains an ongoing review area. Basic HTML assertions and manual keyboard checks do not constitute a complete WCAG conformance audit. Confirm the skip link and any new accessibility tests are actually implemented and passing before marking those specific checks complete.

## 8. Error Handling

- Unknown court records return HTTP 404.
- Invalid typed parameters or overlong search queries return HTTP 422.
- Empty searches render a normal HTML empty state.
- Missing operating hours are displayed as unavailable, not inferred.
- Standard FastAPI error responses may currently be JSON rather than styled HTML pages.

Dedicated user-friendly 404 and 500 templates are planned improvements. Public deployment must not expose detailed application tracebacks or sensitive configuration.

## 9. Frontend Security

Current controls and verification targets include:

- Jinja2 HTML autoescaping for court names and addresses; avoid unreviewed `safe` filters.
- FastAPI validation for search parameters and court IDs.
- A trusted Maps service that constructs the URL rather than accepting arbitrary redirect destinations.
- `target="_blank"` links paired with `rel="noopener noreferrer"`.
- Static assets served only from the intended `app/static/` directory.
- Automated tests for escaping, input validation, and navigation behavior.
- Semgrep static analysis and Trivy container scanning.

**Tracked security finding:** `SEC-FE-001` concerns the dynamic Jinja2 `href="{{ google_maps_url }}"`. The fixed-domain URL generator supports a potential false-positive assessment, but the finding must retain its evidence-supported disposition in `docs/runbooks/security-findings.md`; passing tests alone do not close it.

The Phase 7 container scan also records vulnerability findings requiring triage. Security headers, CSP enforcement, authentication, and authorization need further assessment before public deployment.

## 10. Testing and Verification

| Test area | Relevant file or procedure |
|---|---|
| Homepage | `app/tests/test_web.py` |
| Court directory, search, filtering | `app/tests/test_court_directory_web.py` |
| Detail pages, missing records, Maps link, escaping | `app/tests/test_court_detail_web.py` |
| Maps URL construction | `app/tests/unit/test_maps_service.py` |
| Existing JSON API | `app/tests/integration/test_api.py` |
| Accessibility smoke checks | `app/tests/test_frontend_accessibility.py` (verify file and passing tests) |
| Browser responsiveness and keyboard behavior | Manual desktop/tablet/mobile verification |
| Security | Semgrep, Trivy, dependency consistency, findings register |

Run the complete application suite with `python -m pytest app/tests/ -q` and dependency consistency with `python -m pip check`. The last explicitly reported regression baseline was **42 passing tests with one Starlette deprecation warning**; update the recorded count only from a newer completed run.

## 11. Local Deployment Compatibility

The frontend runs inside the existing FastAPI process. The Dockerfile copies `app/` into the runtime image, including templates and CSS, and the local kind deployment exposes the same application through a Kubernetes Service.

Phase 7 Exercise 5 verifies the frontend routes and CSS in a local Docker image and in the `dc-tennis` kind cluster. Preserve the non-root container security configuration, health probes, resource limits, and API behavior. A live `kubectl set image` change must be reconciled with the Git-managed Deployment manifest or rolled back after testing.

Terraform currently provides a local infrastructure-as-code learning foundation; this frontend work does not imply production cloud infrastructure has been provisioned.

## 12. Known Limitations and Future Enhancements

- Fictional, in-memory court records; no live public DC court data or application database persistence.
- Published court availability is not real-time occupancy or an official reservation.
- No player authentication, profiles, matching, invitations, or scheduling yet.
- No dedicated styled 404/500 pages or JavaScript framework required for current functionality.
- Security findings and public-deployment controls remain under review.
- Future work includes verified public data sources and attribution, PostgreSQL persistence, interactive maps, player coordination, notifications, and public HTTPS deployment.

## Phase 8 — Planned Database-Backed Frontend Integration

The Phase 7 routes and Jinja2 templates remain implemented. In Phase 8, the shared court service will transition from `sample_courts` to a repository backed by PostgreSQL, while preserving the current court API schema, directory search, public-only filter, detail page, and Google Maps URL service.

**Proposed flow:** Browser → FastAPI web route → court service → repository → PostgreSQL → Pydantic court representation → Jinja2. Templates must not query PostgreSQL directly. Source attribution and last-verified information will be displayed when real data is imported; missing operating hours or closures remain unknown. The app will not represent published hours as a guarantee of a free court.

During migration, maintain fictional fixtures for deterministic tests. Add integration tests for database-backed listing, searching, missing records, and source display before removing the production dependency on sample data. No database-backed frontend behavior is claimed as implemented during Exercise 1.


## 13. Related Documentation

- `README.md`
- `docs/architecture/system-overview.md`
- `docs/architecture/kubernetes-overview.md` (if present)
- `docs/security/security-policy.md`
- `docs/runbooks/security-findings.md`
- Project requirements and feature backlog documents

Update this architecture document when routes, data sources, security decisions, deployment architecture, or frontend capabilities materially change. Phase 7 frontend implementation, verification, and pull request integration are complete. Future changes to routes, templates, accessibility, security controls, and deployment behavior will be documented as the application evolves. Outstanding security findings remain tracked separately.


## Phase 8 Exercise 4 — Consolidated Documentation Checkpoint (2026-11-18)

**Status:** Implementation in progress; final Exercise 4 regression, security, deployment review, commit and CI confirmation remain subject to verification. This checkpoint does not declare Phase 8 complete.

- PostgreSQL 17 runs locally through Docker Compose. SQLAlchemy 2.x, Psycopg 3, and Alembic are configured. The initial `courts` and `court_sources` schema is at Alembic revision `70a0a04f5a58`; upgrades, downgrades, and re-upgrades were verified against a disposable database.
- The application court service now uses `app/db/repositories/court_repository.py` and `app/api/mappers/court_mapper.py` to retrieve and map persistent records to the existing Pydantic `Court` response. FastAPI JSON and Jinja2 court routes use the `get_db` session dependency.
- Existing API paths, nested location fields, search and public filtering, HTTP 404/422 handling, and trusted Google Maps directions generation remain the intended compatibility contract.
- The `dc_tennis_test` database holds transaction-isolated fictional fixtures for tests. Existing three-court assumptions are being adapted to those fixtures. The latest reported full run was 80 passed, 2 failed, 1 warning; the two accessibility-test failures were traced to obsolete service signatures, and a subsequent syntax error was identified. A clean final full-suite result has not yet been supplied.
- The normal development database is not seeded with fictional fixtures; real public court records, verified operating hours and closure persistence, provenance-based import, and scheduling remain future work. Published hours must not be presented as guaranteed occupancy or official reservations.
- PostgreSQL integration tests are opt-in through `RUN_DB_TESTS=1`; CI without a PostgreSQL service skips database-dependent tests. A PostgreSQL-backed CI job remains planned. Container/Kubernetes database networking and production-readiness require separate validation.
- Security review continues to track `SEC-FE-001`, historical Trivy image findings, and the Phase 8 OpenTelemetry advisory `CVE-2026-126360`. Record a resolved status only with actual patched-dependency and rescan evidence; preserve all historical results.
- **Documentation cadence:** Routine documentation edits are deferred after this checkpoint until Phase 8 Exercise 6. Continue recording consequential security findings, architecture decisions, and migration changes when they occur. Before final merge, reconcile all eight canonical project documents against the actual repository and verified test/CI evidence.