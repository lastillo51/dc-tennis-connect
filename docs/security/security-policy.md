# DC Tennis Connect — DevSecOps Security Policy

## Exercise 9G evidence clarification (2026-12-17)

The supplied assessment summary records zero container secret findings and zero skipped packages in both dependency audits. P9-SEC-006 is now recorded as zero reported findings for that scan, not proof of absence of secrets. Historical Git exposure remains unassessed. The supplied CI inventory contains only `security-ci.yml` with `RUN_DB_TESTS: "0"`; separate PostgreSQL CI coverage remains owner-reported, not independently substantiated. No workflow change or remediation is authorized by this documentation update.

## Current policy — Phase 9 Exercise 9F

**Project status:** Local functional MVP accepted; cloud learning deployment is the next project objective. Public production security readiness is not established.

**Verification baseline (project-owner reported):** 937 regression tests passed, 7/7 browser checks passed, GitHub Actions passed and separate PostgreSQL integration CI coverage confirmed. Alembic head: `97e9fa1b8428`.

### Security verification and documentation cadence

- Keep automated CI security checks enabled. The security workflow uses Semgrep ERROR enforcement and reporting-only Trivy container and Terraform scans. Do not disable checks to obtain a green pipeline.
- Perform targeted verification for implementation changes and consolidate comprehensive manual scans and documentation reconciliation at phase boundaries.
- Reuse valid regression evidence for documentation-only changes; repeat affected tests when implementation changes warrant it.
- Record findings and assessment limitations in `docs/runbooks/security-findings.md`. Keep raw reports and secrets outside Git.

### Phase 9 deferred remediation decision

The project owner elected to record the observed Phase 9 findings and defer further investigation and remediation to prioritize cloud deployment. This includes the 51 HIGH/CRITICAL container finding occurrences, 13 Semgrep scan errors and other findings recorded in the register. No dependency upgrades, Dockerfile changes, new CI thresholds or manual remediation rescans are planned for this checkpoint. General vulnerability handling requirements below remain in force for future review; this is a phase-specific scheduling decision, not formal risk acceptance or a finding closure.

### Implemented application security and deployment boundary

Phase 9 implements player registration, password hashing, database-backed sessions, cookie and CSRF controls, booking ownership and participant authorization, opt-in profile discovery, transactional scheduling conflict prevention and match lifecycle management. These controls were exercised in local testing; production configuration is not yet verified.

Community bookings are voluntary, not official reservations or guarantees of physical availability. The scheduler assumes 5 AM–8 PM local operating hours; players assess daylight suitability.

Phase 10 should initially use a restricted cloud learning environment with fictional player data. Require access restrictions, least-privilege identities, private database networking, managed secrets and HTTPS with secure session cookies. Verify these controls during deployment; they are not asserted to exist yet. Review outstanding risks before public exposure or processing real player information. Confirmed credential exposure requires prompt action. No public production approval is granted by this policy update.

The general requirements below remain applicable. Historical checkpoint statements are retained separately and do not supersede this current policy.

## 1. Purpose

This document establishes security requirements and development practices for DC Tennis Connect. It covers application development, frontend rendering, infrastructure management, automated testing, vulnerability management, and deployment. The policy evolves as features and technologies are introduced.

## 2. Scope

| Component | Scope |
|---|---|
| Backend | Python, FastAPI, application services, and JSON APIs |
| Frontend | Jinja2, HTML, CSS, JavaScript, web routes, templates, and static assets |
| Dependencies | Python packages and third-party libraries |
| Containers | Docker images and Docker Compose |
| Database | PostgreSQL-backed courts, accounts, sessions, bookings, profiles and matches; isolated test/migration databases; future cloud controls |
| Source control | Git, GitHub, branches, and pull requests |
| CI/CD | GitHub Actions, Pytest, Semgrep, and Trivy |
| Infrastructure | Local Kubernetes with kind and Terraform configurations |
| User data | Implemented authentication, profiles, scheduling and match coordination; fictional player data for learning |

Update this table when new components are introduced.

### Database and ingestion controls — Phase 8 baseline, retained

- Database configuration is loaded from ignored environment files; never commit `.env`, connection credentials, or dumps. Validate target database before migrations and writes.
- SQLAlchemy sessions and parameterized queries separate HTTP handlers from persistence; Jinja2 templates never query the database.
- Alembic changes are versioned, tested on disposable databases, and require backups/review before applying destructive operations to populated databases.
- `source_identifier` is unique per source namespace; this does not establish physical facility uniqueness across datasets.
- DC GIS input is untrusted. Validate attributes and complete responses before planning an import. Unknown public access and official reservation policies must not be invented.
- Dry-run comparison uses a read-only transaction and restricts database names. The apply CLI is restricted to `dc_tennis_test` and the checked-in approval manifest has no approved facilities.
- Approval URL/timestamp validation is not equivalent to independent evidence review; Phase 8 importer provenance limitations are historical; Phase 9 added approval provenance columns. Current importer publication and authorization behavior must be verified separately.
- Integration tests run against isolated PostgreSQL with rollback; The security CI workflow skips database tests; separate PostgreSQL CI coverage was confirmed in Exercise 8.

## 3. Security Principles

- **Least privilege:** Grant only permissions necessary for each component.
- **Secure by default:** Prefer secure initial configurations.
- **Defense in depth:** Use complementary security controls.
- **Automated verification:** Test and scan changes consistently.
- **Minimal exposure:** Limit unnecessary network access and runtime dependencies.
- **Traceability:** Document findings, remediation decisions, and exceptions.
- **Continuous improvement:** Reassess controls as the application evolves.

## 4. Secure Development Requirements

All application and infrastructure changes should:

1. Use dedicated Git feature branches.
2. Be reviewed through GitHub pull requests.
3. Exclude credentials, tokens, and secrets from commits.
4. Validate external and user-provided input.
5. Apply authentication and authorization as relevant features are introduced.
6. Maintain automated tests for implemented functionality.
7. Review applicable security scans before merging.
8. Record consequential decisions as needed and reconcile affected documentation at phase boundaries.
9. Preserve existing API behavior unless an intentional, reviewed change is required.

### 4.1 Frontend Application Security — Phase 7

These requirements apply to the implemented FastAPI/Jinja2 homepage, court directory, and court detail pages, and to future browser-facing features. The Phase 9 frontend also supports player accounts, voluntary community bookings, profiles and match coordination.

**Input handling**

- Validate and constrain search terms, filters, path parameters, and query parameters.
- Treat browser input and external court information as untrusted.
- Validate search length and boolean filters, and type-check court IDs; reject malformed requests with appropriate HTTP status codes.
- Escape reflected values in HTML output, including court names, addresses, and search terms.
- Return understandable errors without disclosing internal implementation details.

**Template rendering**

- Use Jinja2 HTML autoescaping for untrusted content.
- Do not use `|safe`, `Markup`, or equivalent bypasses on untrusted values.
- Do not interpolate untrusted values into executable JavaScript, HTML event handlers, or unsafe URL contexts. HTML escaping alone does not prevent unsafe URL schemes.
- Keep business logic in application services rather than templates.

**External navigation**

- Generate Google Maps directions using `app/api/services/maps_service.py` and `build_google_maps_url(court.location)`, which must construct a fixed HTTPS Google Maps origin and URL-encode destination data.
- Do not render unvalidated `court.google_maps_url` values or other arbitrary external URLs as navigation targets.
- Do not accept arbitrary user-supplied redirect destinations.
- For links opening new tabs, use `rel="noopener noreferrer"` with `target="_blank"`.
- Do not require collection of the user's precise location for basic directions links.

**Static assets and dependencies**

- Serve approved CSS and JavaScript from controlled application paths.
- Minimize third-party scripts and review new frontend dependencies.
- Do not embed credentials, private configuration, or sensitive user data in public assets.

**Browser security**

- Evaluate and test `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and frame protection through `X-Frame-Options` or CSP `frame-ancestors`.
- Evaluate Content Security Policy (CSP) in report-only mode before enforcement; confirm compatibility with templates, CSS, and navigation.
- Enable HSTS only when public HTTPS is correctly configured; do not apply it to local HTTP development.
- Use secure cookie settings and CSRF defenses for implemented sessions and state-changing browser requests.
- Avoid exposing stack traces or debug details in user-facing error pages.

**Accessibility and usability**

- Use semantic HTML, labeled inputs, keyboard-operable controls, and visible focus indicators.
- Provide understandable validation and error messages.
- Review responsive layouts and accessibility against the project's WCAG 2.2 Level AA target.

**Verification**

- Maintain Pytest coverage for web routes, template rendering, HTML escaping, input validation, missing records, Google Maps URL construction, and navigation links.
- Continue Semgrep, Trivy container, and GitHub Actions checks.
- Manually inspect rendered output for escaping, safe external links, and accessibility behavior.

## 5. Continuous Integration Security Controls

### 5.1 Current CI Controls

| Control | Technology | Current enforcement |
|---|---|---|
| Application tests | Pytest | Test failures fail the job |
| Dependency consistency | pip | Dependency conflicts fail the job |
| Static application security | Semgrep | Configured `ERROR` findings fail the job |
| Container vulnerability scanning | Trivy | Findings reported; vulnerability gate deferred |
| Terraform formatting and validation | Terraform | Invalid formatting or configuration fails the IaC job |
| Terraform configuration scanning | Trivy | Findings report-only; scanner execution failures fail the job |
| Workflow permissions | GitHub Actions | Read-only repository permissions in documented workflow |
| Workflow execution | GitHub Actions | Timeouts and concurrency controls |

The Terraform checks were added in Phase 6. Verify the current workflow file whenever enforcement settings change.

### 5.2 Planned CI Improvements

- Pin third-party GitHub Actions to verified commit SHAs.
- Reconcile the outstanding Trivy container vulnerability baseline.
- Introduce reviewed, risk-based vulnerability enforcement.
- Improve scan reporting and historical comparison.
- Expand Kubernetes-specific configuration security checks.
- Maintain frontend route, template, accessibility, and security regression tests as new features are implemented.
- Preserve implemented feature-branch push triggers and pull-request checks targeting `main`.

### 5.3 Branch Protection

GitHub branch protection remains deferred during initial solo development. Manual pull-request review is supported by automated CI checks. Reconsider branch protection before public deployment or when additional contributors join.

## 6. Vulnerability Management

### 6.1 Severity and Prioritization

| Severity | Required handling |
|---|---|
| Critical | Investigate promptly and prioritize remediation |
| High | Prioritize investigation and remediation planning |
| Medium | Document and prioritize based on exposure and impact |
| Low | Track during routine dependency and infrastructure maintenance |
| Unknown | Investigate where potential impact warrants review |

Severity alone does not establish exploitability. Assess affected components, exposure, available fixes, and potential impact.

### 6.2 Finding Status

| Status | Definition |
|---|---|
| Open | Finding identified but not yet assessed |
| Investigating | Applicability and impact under review |
| Remediation Planned | Corrective action identified but incomplete |
| Resolved | Remediation implemented and verified |
| Risk Accepted | Risk formally accepted with documented justification |
| False Positive | Finding determined inapplicable based on evidence |
| Deferred | Open finding whose investigation or remediation is postponed; not resolved or formally risk accepted |

### 6.3 Findings Register

Scan results, remediation evidence, and outstanding risks are maintained in `docs/runbooks/security-findings.md`. This policy defines requirements; the findings register records observations and decisions.

**Phase 7 findings:** `SEC-FE-001` concerns a dynamic Jinja2 Google Maps `href`. Its proposed false-positive disposition requires evidence that the URL is exclusively generated by the trusted fixed-origin Maps service, passing negative tests, an accountable reviewer, and a recorded reassessment date. Do not suppress the entire Semgrep ruleset to address one finding.

The Phase 7 frontend image scan recorded 189 vulnerabilities, including 49 High and 0 Critical. These are recorded findings requiring triage, not a clean bill of health. Preserve historical image baselines separately; confirm image identity, scanner configuration, and scan metadata before comparing counts. A successful report-only Trivy job does not constitute remediation or risk acceptance.

## 7. Security Exceptions and Risk Acceptance

| Field | Required information |
|---|---|
| Finding ID | Unique identifier |
| Affected component | Package, service, or configuration |
| Risk description | Concern and potential impact |
| Justification | Why remediation is deferred |
| Compensating controls | Measures reducing exposure |
| Responsible reviewer | Accountable person |
| Review date | Reassessment date |
| Status | Current exception status |

Review exceptions periodically. Risk acceptance does not mean a vulnerability is resolved and must not conceal findings. A scanner false positive requires evidence of inapplicability, not merely an acceptance of exposure. Document narrowly scoped suppressions, if any, with their rule, rationale, reviewer, and review date.

## 8. Container and Infrastructure Security

### 8.1 Docker and Docker Compose

Containerized services should run as non-root where practical, minimize runtime packages, exclude embedded secrets, use maintained base images, limit published ports, separate application and database services, preserve necessary data, and undergo vulnerability scanning.

### 8.2 Further Container Hardening

- Evaluate multi-stage builds and residual image-layer exposure.
- Pin base images to verified digests.
- Review filesystem permissions and read-only root filesystems.
- Review container resource constraints and capability restrictions.

### 8.3 Kubernetes — Implemented Local Baseline

The Phase 5 kind Deployment uses non-root execution with explicit numeric UID/GID, disabled privilege escalation, dropped Linux capabilities, a `RuntimeDefault` seccomp profile, health probes, and CPU/memory constraints. ConfigMap injection was verified; the demonstration Secret was removed.

Further work includes Kubernetes RBAC, network policies, secure Secret management, and additional configuration scanning before public deployment.

### 8.4 Terraform — Implemented Local Baseline

The Phase 6 configuration uses local demonstration resources, reusable modules, formatting and validation checks, and Trivy IaC scanning. Local state, generated provider directories, and local variable values are excluded from Git; the provider lock file is tracked.

Before cloud provisioning, evaluate encrypted remote state, access controls, locking, recovery, least-privilege cloud identities, and environment separation. IaC scan findings remain report-only under the current policy.

## 9. Secrets and Data Protection

### 9.1 Current Development Practices

- Never commit credentials or tokens to Git.
- Exclude local secret-bearing environment files and Terraform state from version control.
- Apply minimum necessary access to application and database services.
- Avoid exposing sensitive values in logs, CI output, templates, or browser-delivered assets.

### 9.2 Player Data Protection

Phase 9 implements password hashing, session authentication, CSRF defenses, participant and booking ownership authorization, and private-by-default profile discovery. Before storing real player information, verify deployment-specific controls, encryption and data retention/deletion practices.

### Database and Public Data Ingestion Security Requirements

- Use dedicated least-privilege PostgreSQL credentials supplied through approved local configuration or secrets management; never commit passwords or connection URLs containing secrets.
- Restrict PostgreSQL network exposure; do not publish its port to the internet. Separate application access from migration/administrative privileges where feasible.
- Use SQLAlchemy parameter binding; do not interpolate untrusted values into raw SQL or dynamic SQL identifiers.
- Review and version-control Alembic migrations. Test migration upgrade paths and establish a backup/restore approach before loading valuable records.
- Validate imported public data, including source authorization, required fields, coordinates, duplicates, and timestamps. Treat third-party data as untrusted and never execute it as code or HTML.
- Avoid logging secrets, full connection strings, or unnecessary personal information. Keep fictional test data distinct from verified public records.
- Re-run tests and appropriate Semgrep/Trivy scans after introducing SQLAlchemy, Psycopg, Alembic, or new database containers. Preserve unresolved Phase 7 findings and document new evidence in the findings register.
- Before cloud deployment, evaluate encryption in transit and at rest, database identity and access, network isolation, backups, recovery, and operational monitoring.

**Phase 9 status:** Local database dependencies and application controls are implemented; cloud database access controls remain to be established.


## 10. GitHub Actions Security

Workflows should use least-privilege token permissions, avoid unnecessary secrets, use trusted third-party actions, apply timeouts and concurrency controls, and fail when required tests or scanner execution fails. The current workflow supports push filters for `main`, `security/**`, `infra/**`, and, after the Phase 7 trigger update, `feature/**`; it also supports pull requests targeting `main` and manual dispatch. Verify the committed workflow before relying on a trigger. Pin third-party actions to verified commit SHAs as part of future hardening. Review workflow changes before merging.

Do not treat a successful job as proof of zero findings. A blocking Semgrep result requires remediation or a reviewed, documented, narrowly scoped disposition consistent with CI enforcement before merge.

## 11. Deployment Security Requirements

The application has passed local functional MVP acceptance and is preparing for controlled cloud deployment. Local Docker and kind verification does not establish production readiness. Before public deployment, review and implement appropriate controls for authentication and authorization, HTTPS, network exposure, production secrets, database security, outstanding vulnerabilities, logging, monitoring, backups, recovery, CI enforcement, browser security, and user data protection.

A successful CI workflow does not automatically authorize production deployment.

A restricted cloud learning deployment may proceed under the Phase 9 deferral decision, subject to the deployment safeguards above and in the current policy summary. Public production deployment is not approved by that decision.

## 12. Policy Maintenance and Change Management

### 12.1 Review Triggers

Review this policy when a technology or significant feature is introduced, security architecture changes, CI enforcement changes, new data protection requirements arise, or the application approaches public deployment.

### 12.2 Change Process

1. Identify affected policy sections.
2. Update relevant requirements.
3. Review related architecture and findings documentation.
4. Commit changes on a feature branch.
5. Review through a GitHub pull request.
6. Merge approved changes into `main`.

### 12.3 Policy Review History

| Date | Phase | Change | Status |
|---|---|---|---|
| 2026-10-26 | Phase 4 | Reorganized policy and documented initial DevSecOps controls | Historical entry (previously marked proposed) |
| 2026-11-04 | Phase 7 | Integrated frontend security requirements and updated Phase 5–6 control descriptions | Merged into `main` as part of Phase 7 |
| 2026-11-09 | Phase 7 Exercise 5 | Clarified implemented frontend controls, SEC-FE-001 review, Trivy triage, browser headers, accessibility, and feature-branch CI | Merged into `main` as part of Phase 7 |

| 2026-12-17 | Phase 9 Exercise 9F | Phase-boundary verification cadence, implemented application controls and deferred remediation decision | Prepared for review; commit/merge pending |

Update status and date when a revision is actually approved and merged.

## 13. Related Documentation

| Document | Purpose |
|---|---|
| `docs/runbooks/security-findings.md` | Scan results, findings, remediation, and risk decisions |
| `docs/architecture/system-overview.md` | Application architecture and security design |
| `docs/architecture/kubernetes-overview.md` | Local Kubernetes architecture |
| `docs/architecture/terraform-overview.md` | Terraform foundation and state approach |
| `docs/architecture/frontend-overview.md` | Implemented Phase 7 frontend architecture and remaining work |
| `.github/workflows/security-ci.yml` | Automated testing and security scanning |
| `docker/Dockerfile` | FastAPI container build configuration |
| `docker/compose.yaml` | Local application and database services |

Add references as new documentation is created.

## Historical Phase 8 Exercise 4 — Consolidated Documentation Checkpoint (2026-11-18)

**Status:** Implementation in progress; final Exercise 4 regression, security, deployment review, commit and CI confirmation remain subject to verification. This checkpoint does not declare Phase 8 complete.

- PostgreSQL 17 runs locally through Docker Compose. SQLAlchemy 2.x, Psycopg 3, and Alembic are configured. The initial `courts` and `court_sources` schema is at Alembic revision `70a0a04f5a58`; upgrades, downgrades, and re-upgrades were verified against a disposable database.
- The application court service now uses `app/db/repositories/court_repository.py` and `app/api/mappers/court_mapper.py` to retrieve and map persistent records to the existing Pydantic `Court` response. FastAPI JSON and Jinja2 court routes use the `get_db` session dependency.
- Existing API paths, nested location fields, search and public filtering, HTTP 404/422 handling, and trusted Google Maps directions generation remain the intended compatibility contract.
- The `dc_tennis_test` database holds transaction-isolated fictional fixtures for tests. Existing three-court assumptions are being adapted to those fixtures. The latest reported full run was 80 passed, 2 failed, 1 warning; the two accessibility-test failures were traced to obsolete service signatures, and a subsequent syntax error was identified. A clean final full-suite result has not yet been supplied.
- The normal development database is not seeded with fictional fixtures; real public court records, verified operating hours and closure persistence, provenance-based import, and scheduling remain future work. Published hours must not be presented as guaranteed occupancy or official reservations.
- PostgreSQL integration tests are opt-in through `RUN_DB_TESTS=1`; CI without a PostgreSQL service skips database-dependent tests. A PostgreSQL-backed CI job remains planned. Container/Kubernetes database networking and production-readiness require separate validation.
- Security review continues to track `SEC-FE-001`, historical Trivy image findings, and the Phase 8 OpenTelemetry advisory `CVE-2026-126360`. Record a resolved status only with actual patched-dependency and rescan evidence; preserve all historical results.
- **Documentation cadence:** Routine documentation edits are deferred after this checkpoint until Phase 8 Exercise 6. Continue recording consequential security findings, architecture decisions, and migration changes when they occur. Before final merge, reconcile all eight canonical project documents against the actual repository and verified test/CI evidence.

## Historical Phase 8 Exercise 6 review

> **Phase 8 Exercise 6 current-state review (2026-11-25; source snapshot `21e53c4534bd989ff1df5c7422960b85cd9f30b8`).** The sections below record the implemented Phase 8 state. Older planning/checkpoint sections retained later in this file are historical and must not be read as the current implementation status. This update is prepared for review on `feature/postgresql-court-data`; no merge into `main` is asserted.

## Phase 8 Exercise 6 — Verified implementation and remaining scope

- **Implemented in the supplied repository:** PostgreSQL 17 Docker Compose persistence; SQLAlchemy/Psycopg sessions and ORM; Alembic revisions `70a0a04f5a58` → `b83f1c2d9a60` → `61174a56cf41`; PostgreSQL-backed court service, JSON API and Jinja2 pages; Google Maps directions; DC GIS Layer 9 validation, source-identity comparison, dry-run CLI, approval manifest and test-only import command.
- **Data source evaluation (reported during Exercise 5):** 50 DPR candidate properties, 148 source-reported courts, 49 marked active and one with unknown active status (Oxon Run Park, `DPR_0501`). These are candidate/source counts, **not** imported, verified-open, or physically available courts. The JSON download is local and excluded from the Git archive.
- **Not complete:** real DPR record publication; independently verified access and hours for all candidates; persisted approval evidence and verification timestamps for imported records; cross-source duplicate reconciliation; safe updates and production import authorization; player accounts; voluntary community scheduling and QR-code adoption.
- **Scheduling policy:** Future bookings will be voluntary commitments managed by DC Tennis Connect, independent of official DPR reservation systems. They confer no exclusive right to a court and cannot guarantee occupancy or availability. Unknown official reservation requirements remain `NULL` and display as “Unknown.”
- **Release boundary:** Local development only. Exercise 6 documentation, security verification, PR review and merge remain pending.


**Current project phase:** Phase 8 — Exercise 6 final review; merge pending
**Previous project phase:** Phase 7 — Completed
**Deployment status:** Local development; not approved for public production deployment.