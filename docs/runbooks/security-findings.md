# DC Tennis Connect — Security Findings Register

## Exercise 9G evidence clarification (2026-12-17)

The supplied assessment summary records zero container secret findings and zero skipped packages in both dependency audits. P9-SEC-006 is now recorded as zero reported findings for that scan, not proof of absence of secrets. Historical Git exposure remains unassessed. The supplied CI inventory contains only `security-ci.yml` with `RUN_DB_TESTS: "0"`; separate PostgreSQL CI coverage remains owner-reported, not independently substantiated. No workflow change or remediation is authorized by this documentation update.

## Current assessment — Phase 9 Exercise 9F

**Status:** Local functional MVP accepted; preparation for controlled cloud deployment. Public production security readiness is not established.

**Reported baseline:** 937 regression tests passed; 7/7 browser behavior checks passed; Exercise 8 CI passed, including separately confirmed PostgreSQL integration coverage. Alembic head: `97e9fa1b8428`. The container CI build succeeded on retry. Exact assessment commit, scan timestamps, tool versions and image identity are retained in local evidence where available; they are not independently verified here.

| Assessment | Total findings | Priority findings |
|---|---:|---|
| Semgrep SAST | 8 | 0 ERROR |
| pip-audit requirements | 0 | 0 without listed fixes |
| pip-audit installed environment | 12 | 0 without listed fixes |
| Trivy filesystem | 0 | 0 HIGH/CRITICAL |
| Trivy Terraform | 0 | 0 HIGH/CRITICAL |
| Trivy Docker configuration | 1 | 0 HIGH/CRITICAL |
| Trivy container | 202 | 51 HIGH/CRITICAL |
| Committed-source secret scan | 0 | Not applicable |

Semgrep additionally reported 13 scan errors. Their impact on coverage is unknown. Container totals are finding occurrences, potentially including secrets; the supplied Exercise 9G summary records zero container secret findings. Counts are not unique vulnerabilities or proof of exploitability. Zero findings do not establish complete coverage. The installed dependency findings have listed fixes, but compatibility and runtime applicability have not been assessed.

### Phase 9 outstanding findings and decisions

| Reference | Observation | Disposition |
|---|---|---|
| P9-SEC-001 | 8 Semgrep findings | Open — review deferred |
| P9-SEC-002 | 13 Semgrep scan errors | Open — coverage investigation deferred |
| P9-SEC-003 | 12 installed dependency findings | Open — remediation deferred |
| P9-SEC-004 | 1 Docker configuration finding | Open — review deferred |
| P9-SEC-005 | 202 container findings, 51 HIGH/CRITICAL | Open — triage and remediation deferred |
| P9-SEC-006 | Separate container secret count | Zero reported in supplied summary |
| P9-SEC-007 | Historical Git secret exposure | Not assessed by snapshot scan |
| P9-SEC-008 | Trivy reporting-only gates | Existing policy retained |

These group identifiers do not replace historical advisory IDs. No historical finding is closed by this update.

**Decision:** The project owner directed that Phase 9 record observed findings without further investigation, remediation, dependency upgrades, Dockerfile changes, new CI gates or manual rescans. The rationale is to prioritize the cloud deployment learning objective. This is a schedule deferral, not formal acceptance of individual vulnerabilities or a false-positive determination.

**Deployment boundary:** Proceed toward a restricted cloud learning environment with fictional player data, restricted access, least privilege, private database networking, managed secrets and HTTPS for browser access. These are deployment requirements, not claims of implemented cloud controls. Public production exposure and real player data require a separate readiness decision. Reassessment trigger: before public exposure or real-data processing; accountable project owner, exact review date not yet set. Confirmed credential exposure must be handled promptly.

### Evidence and scan history

Phase 9 assessment execution was reported complete (32/32 checks). The table above is the new Phase 9 history entry; exact scan dates and versions are not supplied here. Preserve earlier scans separately; do not infer trends from incomparable images or add their counts together.

Private evidence: `~/dc-tennis-reports/phase9-exercise9-*/`, located using `~/dc-tennis-reports/.phase9-exercise9-report-dir`. Relevant files include `security-baseline.txt`, `security-assessment-results.txt`, `semgrep-results.json`, `pip-audit-requirements.json`, `pip-audit-installed.json`, `trivy-filesystem.json`, `trivy-secrets.json`, `trivy-terraform.json`, `trivy-docker-config.json`, `trivy-container.json`, `container-image-inspect.json` and `container-sbom.cdx.json`. Keep raw reports and credentials outside Git.

Existing CI controls remain enabled: Semgrep blocks configured ERROR findings; Trivy reports findings without blocking on severity. Passing CI does not establish absence of vulnerabilities. The security workflow skips database tests; separate PostgreSQL CI coverage was confirmed by the project owner.

## Historical register — Phases 4–8

The original register below is retained for traceability. Its current-state labels, pending verification instructions and action tracker describe earlier checkpoints, not the current project stage. Unresolved historical findings remain open; their investigation is deferred under the Phase 9 decision above. General evidence and finding-closure rules remain applicable.

> **Phase 8 Exercise 6 current-state review (2026-11-25; source snapshot `21e53c4534bd989ff1df5c7422960b85cd9f30b8`).** The sections below record the implemented Phase 8 state. Older planning/checkpoint sections retained later in this file are historical and must not be read as the current implementation status. This update is prepared for review on `feature/postgresql-court-data`; no merge into `main` is asserted.

## Phase 8 Exercise 6 — Verified implementation and remaining scope

- **Implemented in the supplied repository:** PostgreSQL 17 Docker Compose persistence; SQLAlchemy/Psycopg sessions and ORM; Alembic revisions `70a0a04f5a58` → `b83f1c2d9a60` → `61174a56cf41`; PostgreSQL-backed court service, JSON API and Jinja2 pages; Google Maps directions; DC GIS Layer 9 validation, source-identity comparison, dry-run CLI, approval manifest and test-only import command.
- **Data source evaluation (reported during Exercise 5):** 50 DPR candidate properties, 148 source-reported courts, 49 marked active and one with unknown active status (Oxon Run Park, `DPR_0501`). These are candidate/source counts, **not** imported, verified-open, or physically available courts. The JSON download is local and excluded from the Git archive.
- **Not complete:** real DPR record publication; independently verified access and hours for all candidates; persisted approval evidence and verification timestamps for imported records; cross-source duplicate reconciliation; safe updates and production import authorization; player accounts; voluntary community scheduling and QR-code adoption.
- **Scheduling policy:** Future bookings will be voluntary commitments managed by DC Tennis Connect, independent of official DPR reservation systems. They confer no exclusive right to a court and cannot guarantee occupancy or availability. Unknown official reservation requirements remain `NULL` and display as “Unknown.”
- **Release boundary:** Local development only. Exercise 6 documentation, security verification, PR review and merge remain pending.


> **Purpose:** Living record of security scans, investigations, remediation evidence, residual risks, and follow-up decisions.
> **Current project stage:** Phase 7 completed; Phase 8 Exercise 6 documentation/security review in progress
> **Latest scan evidence in this register:** Phase 8 Exercise 3 Trivy filesystem scan (date not supplied); new Exercise 6 scans have not been supplied. Historical scan counts are retained below.
> **Deployment status:** Local development only; not approved for public deployment.

## 1. Current Security Overview

Update this summary when new evidence is verified. Preserve historical results in Section 2 and the scan history in Section 7.

| Area | Recorded evidence | Assessment |
|---|---|---|
| Application tests | 42 Pytest tests passed at the recorded Phase 7 checkpoint; one dependency deprecation warning | Later security regression results still need recording |
| Dependency consistency | `python -m pip check` passed | Passing at recorded verification |
| Semgrep application scan | 0 findings on 2026-10-25; 1 blocking template-URL finding during Phase 7 | New finding `SEC-FE-001` under investigation; historical baseline retained |
| Trivy targeted image rescan | 0 High/Critical findings after packaging-tool removal | Must be reconciled with full image baseline |
| Trivy full image baseline | 164 findings, including 44 High (2026-10-25) | Historical baseline; unresolved findings require triage |
| Trivy Phase 7 frontend image | 189 recorded vulnerability findings, including 49 High (2026-11-08, Trivy 0.76.1) | Image ID recorded; confirm image identity against Docker, secret results, and report provenance; triage High findings |
| Trivy Terraform IaC scan | 0 findings recorded; date and scanner version missing | Reported zero; evidence metadata incomplete |
| Trivy Phase 8 dependency scan | 1 Medium finding in `requirements.txt`: `opentelemetry-api` 1.45.1, CVE-2026-126360; Trivy 0.76.1; date not supplied | Patched version 1.45.2 reported; dependency update and post-fix verification not yet evidenced |
| GitHub Actions | Four jobs reported passing during Phase 6, including Terraform IaC | Run URL, commit, and tool versions still need recording; Phase 7 finding not yet verified in CI |
| Post-remediation container runtime | No explicit evidence linked in this register | Evidence not yet recorded |
| Container image layers | Packaging tools uninstalled in a later layer | Residual exposure needs assessment |

**Do not combine scan results without matching the target image/configuration, scanner version, vulnerability database, scan date, and options.** In particular, the targeted zero-High result does not invalidate the 44-High full image baseline.

### Exercise 6 security evidence and open work

The supplied source snapshot pins `opentelemetry-api==1.45.2`, but contains no new scan output establishing the current vulnerability status. Historical Trivy image High findings and `SEC-FE-001` remain governed by their recorded evidence and must not be silently closed. The reported GitHub Actions #34 Python test failure was traced to a missing database-dependency override in a no-DB API test; the user reported the CI fix checks completed. Record the successful replacement run ID/URL and commit before declaring the entire workflow verified.

**Implementation review finding (pending remediation):** `app/importers/service.py` includes a `test_import_preserves_unknown_reservation_policy` function referencing `make_candidate` outside a test module. Move this test into `app/tests/integration/test_court_import_service.py` and remove it from production code after checking whether an equivalent test already exists. Do not assert the correction has been made.

**Pre-merge evidence needed:** fresh Semgrep and Trivy reports with timestamps, versions and target hashes; both CI-style and database-enabled pytest results; approval manifest still empty; branch/PR review; no sensitive files staged.

## 2. Security Scan Baselines

### 2.1 Trivy — Full Container Image Baseline

| Field | Recorded value |
|---|---|
| Scanner | Trivy 0.76.1 |
| Date | 2026-10-25 |
| Image | `dc-tennis-connect:dev` |
| Image ID | `sha256:364ca4eccae0b416dcd6ac2f10025acb9dd2f7554527ff07b7a2cdff96ca2d4a` |
| Scope | UNKNOWN, LOW, MEDIUM, HIGH, CRITICAL |
| Detailed report | `~/trivy-lab/trivy-results.json` (local only) |

| Severity | Findings |
|---|---:|
| Critical | 0 |
| High | 44 |
| Medium | 58 |
| Low | 61 |
| Unknown | 1 |
| **Total** | **164** |

These are scanner findings, not necessarily unique packages or confirmed exploitable vulnerabilities. This is **not** a clean security baseline.

### 2.2 Trivy — Targeted Container Image Scans

| Scan | High/Critical findings | Notes |
|---|---:|---|
| Before packaging-tool remediation | 4 | Four packaging-related advisories |
| After packaging-tool remediation | 0 | Previously reported advisories no longer detected |

**Open discrepancy:** Equivalent image identity, scan date, scanner/database versions, and flags have not been established for comparison with Section 2.1. The 44 High findings remain outstanding.

### 2.3 Semgrep — Application Source Baseline

| Field | Recorded value |
|---|---|
| Scanner | Semgrep CLI 1.182.1 |
| Date | 2026-10-25 |
| Target | `app/` |
| Ruleset | `p/security-audit` |
| Branch | `security/initial-scanning` |
| Detailed report | `~/semgrep-lab/semgrep-results.json` (local only) |

| Severity | Findings |
|---|---:|
| Error | 0 |
| Warning | 0 |
| Info | 0 |
| Unknown | 0 |
| **Total** | **0** |

No findings were reported under this ruleset at that time. This does not establish that the application has no security weaknesses.

### 2.4 Trivy — Terraform IaC Baseline (Phase 6)

| Field | Recorded value |
|---|---|
| Scanner | Trivy configuration scanner |
| Scan type | Infrastructure as Code / misconfiguration |
| Target | `terraform/` |
| Date | **Not recorded — add actual scan date** |
| Trivy version | **Not recorded — add installed version** |
| Branch | `infra/terraform-foundation` |
| Detailed report | `~/trivy-lab/terraform-config-results.json` (local only) |
| Command | `trivy config --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL terraform/` |

| Severity | Recorded findings |
|---|---:|
| Critical | 0 |
| High | 0 |
| Medium | 0 |
| Low | 0 |
| Unknown | 0 |
| **Total** | **0** |

The supplied document records zero Terraform misconfigurations. **Confirm the command completed successfully and fill in the scan date/version before treating this as a fully evidenced baseline.** Zero findings do not guarantee secure infrastructure, and the current configuration manages only local demonstration resources.

### 2.5 Semgrep — Phase 7 Frontend Scan (Exercise 4)

| Field | Recorded value |
|---|---|
| Scanner | Semgrep CLI; exact version not recorded for this scan |
| Date | Not recorded — enter actual scan date |
| Target | `app/` |
| Ruleset | `p/security-audit` |
| Branch | `feature/frontend-foundation` (reported development branch) |
| Command | `semgrep scan --config p/security-audit app/` |
| Result | 1 code finding, labeled **Blocking** by Semgrep |
| Rule | `generic.html-templates.security.var-in-href.var-in-href` |
| Location | `app/templates/courts/detail.html:82` at time of scan |
| Detailed report | Terminal output; JSON report not recorded |

The rule flags the dynamic Jinja2 attribute `href="{{ google_maps_url }}"` as a potential XSS vector. **Blocking** is the scanner's reported designation; no independent numeric severity or exploitability rating has been established. This is a *new scan*, not a revision to the 2026-10-25 zero-finding baseline in §2.3.

**Current disposition:** Investigating; likely false positive **if** the frontend obtains the URL exclusively from `build_google_maps_url(court.location)` and that function always constructs a fixed HTTPS Google Maps URL. Verification and a documented decision are still required.

### 2.6 Trivy — Phase 7 Frontend Container Scan (Exercise 5)

**Record status:** Vulnerability counts, scan date, and scanner version are recorded. Image identity confirmation, report provenance, and secret-scanning outcome remain to be entered. This is a separate image scan, not an update to the Phase 4 baseline.

| Field | Recorded value |
|---|---|
| Image | `dc-tennis-connect:frontend-v1` |
| Image ID (recorded; verify against Docker) | `sha256:e6c6ca9caecdc08e8757209ad8180f7c674627c851e776924e223b98800e1e19` |
| Scanner version (recorded) | Trivy 0.76.1 |
| Scan date (recorded) | 2026-11-08; exact time not recorded |
| Scan target | Docker image archive: `/tmp/dc-tennis-frontend-v1.tar` (temporary) |
| Command | `trivy image --input /tmp/dc-tennis-frontend-v1.tar --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL` |
| Vulnerability report | `~/trivy-lab/frontend-v1-results.json` (local only; confirm saved) |
| Secret scan outcome | **Pending entry:** supply finding count from completed `--scanners vuln,secret` JSON report; verify scanner execution succeeded |
| Branch / commit | `feature/frontend-foundation`; exact commit SHA not recorded |
| Metadata completeness | Partial — report confirmation, image identity check, secret count and commit SHA pending |

#### Recorded vulnerability counts

| Severity | Findings |
|---|---:|
| Critical | 0 |
| High | 49 |
| Medium | 75 |
| Low | 65 |
| Unknown | 0 |
| **Total** | **189** |

The counts total 189 and are preserved as supplied. **They are not a verified clean scan.** The absence of Critical findings does not remove the need to investigate the 49 High findings. The counts do not include secret findings, which require a separate review.

#### Evidence still needed for final sign-off

| Evidence | How to verify | Status |
|---|---|---|
| Image ID | `sudo docker image inspect dc-tennis-connect:frontend-v1 --format '{{.Id}}'` | Compare with recorded SHA256 |
| Secret findings | Count `Results[].Secrets` in the completed Trivy JSON report generated with `--scanners vuln,secret` | Pending entry |
| Report provenance | Confirm local JSON report exists and matches image, date, scanner options | Pending confirmation |
| Git revision | `git rev-parse HEAD` on the scanned source revision, if known | Pending entry |
| High findings | Record advisory IDs, affected packages, exposure and remediation decisions | Open |

**Do not copy secret values or raw scanner reports containing sensitive data into Git.**

#### Assessment and follow-up

- **Historical comparison:** The Phase 4 full-image baseline (§2.1) recorded 164 findings, including 44 High. The two results concern different image builds and cannot establish a vulnerability increase or decrease without comparable scanner versions, databases, targets, and scan options.
- **Exposure:** Local development only; public deployment remains unapproved.
- **Next checks:** Confirm the recorded image ID against `docker image inspect`; confirm the JSON report and exact command; enter the secret-finding count from the completed dual-scanner run; inspect the 49 High advisories, fixes and exposure; record decisions per advisory or affected component.
- **Remediation:** Rebuild and rescan after approved changes. Preserve this baseline for historical comparison.

### 2.7 Trivy — Phase 8 Exercise 3 Python Dependency Scan

**Record status:** Initial vulnerability finding reported by the developer; remediation and post-fix scan results have not yet been supplied. This filesystem dependency scan is not comparable to the container-image baselines in §§2.1 and 2.6.

| Field | Recorded value |
|---|---|
| Scanner | Trivy 0.76.1 (reported) |
| Scan date | Not supplied — enter actual date from scan evidence |
| Phase | Phase 8, Exercise 3, Step 11H |
| Scan type | Filesystem vulnerability scan (`pip` dependency manifest) |
| Target | `requirements.txt` |
| Command | `trivy fs --scanners vuln --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL .` |
| Report source | Developer-provided terminal output; JSON report not supplied |
| Branch / commit | `feature/postgresql-court-data`; exact scan commit not supplied |
| Vulnerability | `CVE-2026-126360` — quadratic-time traceparent parsing, potential denial of service |
| Package / vulnerable version | `opentelemetry-api` 1.45.1 |
| Fixed version reported by Trivy | 1.45.2 |
| Remediation status | **Pending verification** — updated manifest and successful rescan not yet evidenced |

| Severity | Findings |
|---|---:|
| Critical | 0 |
| High | 0 |
| Medium | 1 |
| Low | 0 |
| Unknown | 0 |
| **Total** | **1** |

**Risk assessment:** The project remains in local development. Actual exploitability depends on use of the affected traceparent parser and exposure to untrusted inputs; this has not been established. Continue local development with the finding tracked, but do not treat deferral as remediation or production approval.

**Remediation plan:** Pin `opentelemetry-api==1.45.2` in `requirements.txt`, install the updated manifest, verify `python -m pip check`, run `RUN_DB_TESTS=1 python -m pytest app/tests/ -q`, and repeat the Trivy filesystem scan. Record the actual scan date, resulting count, installed version, and Git revision. Only then change the finding to **Resolved** if the advisory is no longer reported.

## 3. Individual Security Findings

Keep one row per investigated advisory or configuration issue. Preserve closed findings for traceability. The 49 High findings in the Phase 7 image are an aggregate scan count, not 49 individually triaged records.

| ID | Component | Advisory | Detected version | Reported fix | Current status |
|---|---|---|---|---|---|
| SEC-001 | `msgpack` | GHSA-6v7p-g79w-8964 | 1.1.2 | 1.2.1 | Investigating — absent from targeted rescan |
| SEC-002 | `setuptools` | CVE-2025-47273 | 70.3.0 | 78.1.1 | Investigating — source unconfirmed |
| SEC-003 | `urllib3` | CVE-2026-97687 | 2.7.0 | 2.8.0 | Investigating — absent from targeted rescan |
| SEC-004 | `urllib3` | CVE-2026-97689 | 2.7.0 | 2.8.0 | Investigating — absent from targeted rescan |
| SEC-018 | `opentelemetry-api` | CVE-2026-126360 | 1.45.1 | 1.45.2 | Open — remediation verification pending |

### 3.1 Packaging Dependency Investigation and Remediation Evidence

- **Observed origin:** `msgpack` 1.1.2 and `urllib3` 2.7.0 were found bundled with `pip` 26.2.2 under `pip/_vendor`, rather than listed as separate packages by `pip list` or `importlib.metadata`.
- **Unconfirmed origin:** `setuptools` was not found in the searched runtime directories.
- **Change:** Dockerfile updated to uninstall Python packaging tools after installing application dependencies. Image rebuilt, exported, and rescanned.
- **Recorded checks:** Targeted High/Critical rescan reported zero; 16 Pytest tests passed; `python -m pip check` reported no broken requirements.
- **Residual risk:** Files from removed packaging tools may remain in earlier image layers. Evaluate a multi-stage build and rescan the distributed image.

Do not mark SEC-001 through SEC-004 fully resolved until the image-baseline discrepancy and remaining exposure are investigated or explicitly assessed and accepted.

### 3.2 SEC-FE-001 — Dynamic Google Maps URL in Jinja2 `href`

| Field | Value |
|---|---|
| Finding ID | `SEC-FE-001` |
| Scanner / rule | Semgrep — `generic.html-templates.security.var-in-href.var-in-href` |
| Location | `app/templates/courts/detail.html:82` (at detection) |
| Reported classification | Blocking; potential XSS through unsafe URL scheme |
| First detected | Phase 7 Exercise 4; exact date pending |
| Status | **Investigating — proposed false positive, not yet closed** |
| Owner / reviewer | To be recorded |
| Next review date | To be recorded |

**Observed behavior:** The template uses `href="{{ google_maps_url }}"`. Semgrep flags the variable because a URL supplied from an untrusted source could use a `javascript:` scheme. HTML escaping alone does not enforce safe URL schemes.

**Application-specific investigation:** The intended route calls `build_google_maps_url(court.location)` from `app/api/services/maps_service.py` and passes the resulting URL into the template. The Maps service is expected to use a fixed `https://www.google.com/maps/dir/` prefix with URL-encoded destination data. The court records' optional `google_maps_url` field should not be substituted as an unvalidated link.

**Evidence to record before disposition:**

- [ ] Confirm the current route passes only the URL returned by the trusted Maps service.
- [ ] Confirm the Maps service fixes the HTTPS scheme and Google Maps host and encodes destination input.
- [ ] Pass existing Maps service unit tests.
- [ ] Pass a malicious-looking address test confirming it cannot change the URL scheme or host.
- [ ] Pass the complete Pytest suite after the security test is added.
- [ ] Re-run Semgrep and record the actual finding count, version, date, and command.
- [ ] Record reviewer, rationale, and next review date for a final false-positive decision or remediation.

**Risk decision:** Do not change the status to `False Positive` merely because the current application is local or because tests pass. If the controls above are confirmed, document a rule-specific false-positive decision with evidence. If the URL can be controlled externally, remediate before closing. If Semgrep still reports the pattern, retain the finding and document its disposition; do not disable the full ruleset.

### 3.3 Phase 7 Exercise 4 — Step 11H Security Regression Verification

This section records final verification evidence for the frontend security review. Keep historical baselines in Section 2 unchanged. Update the pending entries **only after executing the relevant checks** on `feature/frontend-foundation`.

| Verification | Command or evidence | Recorded outcome | Status |
|---|---|---|---|
| Earlier regression baseline | `python -m pytest app/tests/ -q` | 42 passed, 1 `StarletteDeprecationWarning` (user-reported) | Passed at earlier checkpoint |
| Court-name HTML escaping | `python -m pytest app/tests/test_court_detail_web.py -k escapes -v` | Final targeted result not recorded | Pending |
| Court-address HTML escaping | Same targeted command; verify test collected | Final targeted result not recorded | Pending |
| Google Maps frontend security | `python -m pytest app/tests/test_court_detail_web.py -k google_maps -v` | Final targeted result not recorded | Pending |
| Maps service unit tests | `python -m pytest app/tests/unit/test_maps_service.py -v` | Final Step 11H result not recorded | Pending |
| Invalid query and court-ID tests | Targeted directory/detail Pytest checks | Final Step 11H result not recorded | Pending |
| Full regression suite after security changes | `python -m pytest app/tests/ -q` | New total not recorded; earlier baseline was 42 passed | Pending |
| Dependency consistency | `python -m pip check` | Previously reported passing; final Step 11H result not recorded | Pending |
| Semgrep rescan | `semgrep scan --config p/security-audit app/` | Final rescan result, date and version not recorded | Pending |

**Known test warning:** `StarletteDeprecationWarning` concerning `httpx`/`starlette.testclient` is tracked as dependency maintenance. It is not, by itself, a confirmed vulnerability or a failing test.

**SEC-FE-001 verification requirements:** Confirm that the frontend obtains the navigation URL exclusively from `build_google_maps_url(court.location)`; confirm the service fixes the HTTPS Google Maps origin and encodes destination data; execute the malicious-address regression test; and record the Semgrep rescan result. A passing Pytest suite does not automatically close the scanner finding.

**Evidence to complete:** Actual test counts, Semgrep version, scan date, Git commit SHA, finding count, local report path (if saved), reviewer, final disposition, and reassessment date. If the generic rule still flags the trusted dynamic `href`, document the rule-specific false-positive reasoning and decide how the blocking CI gate will handle the reviewed result. Do not disable the entire ruleset.

### 3.4 SEC-018 — OpenTelemetry Traceparent Parsing Denial of Service

| Field | Value |
|---|---|
| Finding ID | `SEC-018` |
| Advisory | `CVE-2026-126360` |
| Scanner / scope | Trivy 0.76.1; filesystem vulnerability scan of `requirements.txt` |
| First detected | Phase 8 Exercise 3; exact scan date not supplied |
| Severity | Medium |
| Affected package | `opentelemetry-api` 1.45.1 |
| Reported fixed version | 1.45.2 |
| Status | **Remediation candidate pinned; post-fix scan evidence pending** |
| Owner / reviewer | To be recorded |
| Next review date | To be recorded |

**Finding:** Trivy reported a denial-of-service vulnerability involving quadratic-time parsing of traceparent input. The scan reported one Medium finding and no High or Critical findings in the scanned dependency manifest. This does not establish the absence of other vulnerabilities in container images or deployed environments.

**Remediation state in supplied repository:** `requirements.txt` pins `opentelemetry-api==1.45.2`. This confirms the pin change, but does **not** prove the finding is resolved until a post-change Trivy scan is recorded.

**Verification checklist:**

- [x] Confirm the updated version is pinned in `requirements.txt` (`1.45.2`); installed environment still requires independent verification.
- [ ] Run `python -m pip install -r requirements.txt` and `python -m pip check` successfully.
- [ ] Run `RUN_DB_TESTS=1 python -m pytest app/tests/ -q` successfully.
- [ ] Repeat the Trivy filesystem vulnerability scan and confirm `CVE-2026-126360` is no longer reported.
- [ ] Record scan date, scanner version, Git commit, result count, reviewer, and remediation decision.

**Closure rule:** Mark **Resolved** only after the post-upgrade scan and regression evidence are recorded. A local development deferral is not a finding closure and does not authorize public deployment.

### 3.5 Finding Status Definitions

| Status | Meaning |
|---|---|
| Open | Identified; assessment pending |
| Investigating | Origin, applicability, or exposure being evaluated |
| Remediation Planned | Corrective action identified but not complete |
| Resolved | Remediation implemented and verified with evidence |
| Risk Accepted | Documented acceptance with rationale, reviewer, and review date |
| False Positive | Evidence demonstrates that the finding does not apply |

## 4. GitHub Actions Security CI

### 4.1 Recorded Phase 4 Baseline

| Field | Recorded value |
|---|---|
| Workflow | DC Tennis Connect Security CI |
| File | `.github/workflows/security-ci.yml` |
| Branch at initial successful run | `security/initial-scanning` |
| Initial successful execution date | 2026-10-25 |
| Workflow page | https://github.com/lastillo51/dc-tennis-connect/actions/workflows/security-ci.yml |
| Recorded commit | `c602d7734ad14c4bf737aadd02ce64e1110b4d63` |
| Specific successful run URL | Not recorded |

The workflow page is not an individual run. The commit has not been independently matched to a specific run in this register.

| Check | Recorded result | Enforcement |
|---|---|---|
| Pytest | Passed | Test failures fail job |
| Dependency consistency | Passed | `pip check` failures fail job |
| Semgrep | Passed | Configured `ERROR` findings fail job |
| Trivy container image | Passed | Findings report-only; scanner execution failures should fail job |

Implemented controls include separate jobs, push/PR checks, read-only repository token permissions, job timeouts, concurrency controls, and image builds on GitHub-hosted runners.

### 4.2 Phase 6 Terraform CI — Reported Passing; Evidence Metadata Pending

| Check | Intended enforcement | Verification status |
|---|---|---|
| Terraform formatting | Fail on formatting errors | Reported passed; run evidence pending |
| Terraform initialization | Fail on initialization errors | Reported passed; run evidence pending |
| Terraform validation | Fail on invalid configuration | Reported passed; run evidence pending |
| Trivy IaC scan | Report misconfigurations; scanner errors fail job | Reported passed; run evidence pending |

The user reported that all four CI jobs passed during Phase 6. Record the Terraform job run URL, commit SHA, tool versions, and any differences from the local IaC scan to complete the evidence trail. The Phase 7 Semgrep finding requires its own review and subsequent CI verification.

### 4.3 Phase 7 Frontend CI — Merge Completed; Run Evidence Pending

The Phase 7 frontend pull request was reported squash-merged into `main`, and the feature branches were deleted. The original workflow excluded `feature/**` from push triggers; adding that pattern was recommended. This register still lacks the exact Phase 7 CI run URL, commit SHA, job outcomes, and confirmation of the committed trigger configuration. Record those details before describing Phase 7 CI as independently verified. The merge does not close `SEC-FE-001` or remediate Trivy findings.

### 4.4 CI Limitations

- Passing security jobs does not prove the absence of vulnerabilities.
- Scanner results may vary by tool version, rules, databases, and target contents.
- GitHub Actions dependencies are not yet documented as pinned to verified commit SHAs.
- Branch protection is deferred for solo development; PR checks are reviewed manually.
- Trivy vulnerability and IaC misconfiguration findings are currently planned to remain report-only until risk-based gates are defined.

## 5. Risk Decisions and Prioritization

| Severity | Handling |
|---|---|
| Critical | Investigate promptly; assess blocking work or deployment |
| High | Prioritize exposure, applicability, and available fixes |
| Medium | Track and schedule remediation; escalate exposed issues |
| Low | Review during routine maintenance |
| Unknown | Investigate context and classify where possible |

**Current decisions:** Continue local development; public deployment is not approved. Keep container-image Trivy findings report-only pending a reconciled baseline and risk-based enforcement decision. The historical 44 High findings and the Phase 7 image’s 49 recorded High findings both require assessment; do not add them together as unique vulnerabilities. Defer branch protection while manually reviewing CI results.

Deferral is **not** remediation or formal risk acceptance. A formal exception must identify the finding, justification, compensating controls, accountable reviewer, and reassessment date.

## 6. Open Actions Tracker

| ID | Action | Priority | Status | Completion evidence |
|---|---|---|---|---|
| ACT-001 | Reconcile targeted and full Trivy image scans | High | Open | Compare image IDs, dates, versions, databases, flags |
| ACT-002 | Triage 44 High image findings | High | Open | Record applicability, fixes, and decisions |
| ACT-003 | Link post-remediation runtime verification | Medium | Evidence pending | Startup, non-root execution, health/court endpoints |
| ACT-004 | Evaluate multi-stage runtime image | Medium | Planned | Rebuild, rescan, assess image layers |
| ACT-005 | Record exact successful Phase 4 CI run | Low | Open | Run URL and associated commit |
| ACT-006 | Pin GitHub Actions dependencies | Medium | Planned | Verified full commit SHA references |
| ACT-007 | Establish risk-based container Trivy gate | Medium | Deferred | Reviewed baseline and enforcement policy |
| ACT-008 | Review Medium, Low, and Unknown image findings | Routine | Planned | Scheduled reassessment |
| ACT-009 | Complete Terraform IaC scan metadata | Low | Open | Actual date, version, successful scan evidence |
| ACT-010 | Record Terraform CI verification evidence | Medium | Evidence pending | Run URL, commit, formatting/validation/scan results |
| ACT-011 | Define IaC misconfiguration enforcement | Medium | Planned | Risk-based policy and thresholds |
| ACT-012 | Expand IaC controls for cloud deployment | Future | Planned | Cloud-specific security review and scan evidence |
| ACT-013 | Investigate and disposition `SEC-FE-001` | High | Investigating | URL data flow, negative test, Semgrep rescan, reviewer decision and date |
| ACT-014 | Record Phase 7 Semgrep scan metadata | Low | Open | Date, version, branch/commit, scan output |
| ACT-015 | Complete Step 11H final security regression evidence | Medium | Pending | Targeted and full test counts, dependency check, Semgrep rescan and SEC-FE-001 disposition |
| ACT-016 | Complete Phase 7 frontend image scan evidence and secret review | High | Partially recorded | Date/version recorded; verify image ID and JSON report, enter secret count and commit SHA |
| ACT-017 | Triage Phase 7 frontend image High findings | High | Open | Review 49 recorded High findings, affected components, fixes, exposure and decisions |
| ACT-018 | Remediate and verify OpenTelemetry advisory `SEC-018` | Medium | Pending verification | Pin 1.45.2, pass dependency and regression checks, rescan, record date/commit and reviewer |

## 7. Scan History and Repeatable Workflow

### 7.1 Scan History

Append new rows; do not overwrite older results. A dash means not applicable or not recorded, **not zero**.

| Date | Scanner / scope | Target | Critical | High | Medium | Low | Unknown | Notes |
|---|---|---|---:|---:|---:|---:|---:|---|
| 2026-10-25 | Trivy image, full severity | `dc-tennis-connect:dev` | 0 | 44 | 58 | 61 | 1 | Image ID and report in §2.1 |
| Not recorded | Trivy image, targeted pre-remediation | Image not recorded | — | — | — | — | — | 4 combined High/Critical |
| Not recorded | Trivy image, targeted post-remediation | Image not recorded | — | — | — | — | — | 0 combined High/Critical |
| 2026-10-25 | Semgrep `p/security-audit` | `app/` | — | — | — | — | — | 0 total findings; §2.3 |
| Not recorded | Trivy Terraform IaC | `terraform/` | 0 | 0 | 0 | 0 | 0 | Reported 0; metadata incomplete; §2.4 |
| Not recorded | Semgrep `p/security-audit`, Phase 7 | `app/` | — | — | — | — | — | 1 blocking finding `SEC-FE-001`; severity counts not recorded; §2.5 |
| 2026-11-08 | Trivy image, Phase 7 frontend | `dc-tennis-connect:frontend-v1` | 0 | 49 | 75 | 65 | 0 | 189 recorded vulnerabilities; version 0.76.1; secret results and image ID confirmation pending; §2.6 |
| Not supplied | Trivy 0.76.1 filesystem vulnerability scan, Phase 8 Exercise 3 | `requirements.txt` | 0 | 0 | 1 | 0 | 0 | `CVE-2026-126360` in `opentelemetry-api` 1.45.1; fixed version 1.45.2 reported; post-fix rescan pending; §2.7 |
**Pending:** Append a separate dated Phase 7 Semgrep rescan row when its result is recorded. Do not overwrite the initial finding.

### 7.2 Procedure for Future Scans

1. Record date, branch/commit, target image ID or IaC path, scanner version, rule/database information, and exact command.
2. Save detailed reports outside Git unless sanitized and explicitly approved for inclusion.
3. Append a new history entry without deleting older observations.
4. Update the current overview only after checking scan comparability.
5. Add or update individual findings and remediation evidence.
6. Record regression tests and runtime verification after changes.
7. Update open actions and review the Markdown diff before committing.

### 7.3 New Finding Template

Copy and complete this template for each new actionable issue:

```markdown
#### SEC-XXX — Finding title

- **Scanner / advisory:**
- **Component and version:**
- **First detected:**
- **Severity / exposure:**
- **Evidence / report:**
- **Status:** Open
- **Owner / reviewer:**
- **Remediation or risk decision:**
- **Verification:**
- **Next review date:**
```

## 8. Repository Handling and Review Triggers

This Markdown register is intended for Git. Keep raw scanner JSON, Docker image archives, local `.env` files, Terraform state, private `.tfvars` values, credentials, and other sensitive artifacts outside the repository. Review staged changes before committing.

**Review this register after:** A new Trivy or Semgrep scan; dependency, base-image, or Terraform change; CI policy change; completion of an open action; or preparation for cloud deployment.

**Project context:** DC Tennis Connect runs locally, uses fictional court data, and does not currently store production player information. This limits current external exposure but does not eliminate development-environment risk or future deployment obligations.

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