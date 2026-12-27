# DC Tennis Connect

**Washington, D.C. public tennis court discovery and player coordination — an end-to-end DevSecOps learning project.**

**Status (December 27, 2026):** Phases 1–9 and Phase 10 Exercises 1–6 complete. Exercise 7 (documentation and decommissioning) is in progress. The temporary AWS instance is stopped; final teardown and integration into `main` remain pending. This project is not approved for production use.

## 1. Application overview

DC Tennis Connect helps recreational players discover public courts, review published facility information, obtain Google Maps directions, coordinate voluntary court bookings and find hitting partners.

Implemented capabilities include:

- Searchable public court directory and individual facility pages, with source attribution and published operating information where verified.
- Google Maps directions using fixed-host navigation URLs, without a paid Maps API key.
- Registration, authentication, player profiles, privacy settings and player discovery.
- Community scheduling with conflict checks and booking-associated match invitations.
- Match lifecycle management, including pending, accepted, declined, cancelled, completed and expired states.
- Responsive server-rendered frontend and JSON API backed by PostgreSQL.

**Availability disclaimer:** Community bookings are voluntary arrangements, not official DPR reservations or exclusive rights to a court. The application does not measure real-time occupancy or guarantee access. Unknown official reservation information remains unknown rather than being inferred.

The accepted cloud dataset contained three approved facilities and sixteen logical scheduling units. This is a limited demonstration dataset, not a complete inventory of Washington, D.C. courts.

## 2. Technology stack

| Area | Technologies |
|---|---|
| Development | Linux, Bash, Python 3.14, Git, GitHub |
| Application | FastAPI, Pydantic, Jinja2, HTML, CSS, JavaScript |
| Persistence | PostgreSQL 17, SQLAlchemy, Psycopg, Alembic |
| Testing | Pytest, PostgreSQL integration tests, automated browser verification |
| Containers | Docker, Docker Compose; Kubernetes with kind for local learning |
| Infrastructure | Terraform, AWS VPC, EC2, encrypted EBS |
| CI/CD | GitHub Actions, OIDC, AWS STS, Amazon ECR |
| Security assessment | Semgrep, pip-audit, Trivy, secret detection |
| Cloud access and configuration | IAM Identity Center, IAM, Systems Manager, Parameter Store |
| Operations | CloudWatch, CloudTrail, Caddy, S3, SHA-256 integrity verification |

Kubernetes was implemented locally; the temporary AWS deployment used Docker Compose rather than a managed Kubernetes service.

## 3. Local development and testing

Use the existing local PostgreSQL configuration and ignored environment file. Do not reuse cloud credentials or point local tests at the cloud database. Consult the existing database and repository runbooks for environment setup and migration procedures.

From the repository root, with the local database available and the virtual environment configured:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m alembic current
python -m uvicorn app.main:app --reload
```

| Local URL | Purpose |
|---|---|
| http://127.0.0.1:8000/web | Homepage |
| http://127.0.0.1:8000/web/courts | Court directory |
| http://127.0.0.1:8000/courts/ | Court API |
| http://127.0.0.1:8000/health | Health endpoint |
| http://127.0.0.1:8000/docs | Interactive API documentation |

Run the non-database suite or, after confirming a disposable local test database and its connection settings, the integration suite:

```bash
RUN_DB_TESTS=0 python -m pytest app/tests/ -q
DB_NAME=dc_tennis_test RUN_DB_TESTS=1 python -m pytest app/tests/ -q
```

Never run destructive test fixtures against an operational database. The historical test-only court importer must not be used for cloud writes.

## 4. Repository organization

```text
app/                  Application routes, services, models, templates and tests
alembic/              Database migrations
scripts/              Local diagnostics and court import tooling
data/                 Court approval inputs (where tracked)
docker/               Container build and deployment configuration
kubernetes/           Local orchestration exercises
terraform/            Infrastructure configuration and environments
deploy/cloud/         Cloud deployment and recovery scripts
.github/workflows/    CI and historical cloud deployment automation
docs/                 Requirements, architecture, security and runbooks
```

## 5. Verified project accomplishments

| Milestone | Accepted result |
|---|---|
| Phase 9 local regression | 937 passed (historical) |
| Browser verification | 7/7 passed (historical) |
| Cloud functional acceptance | 42/42 |
| Infrastructure and development VM recovery | 35/35 |
| Continuous deployment | 16/16 |
| Safe operational pause | 20/20 |
| Application rollback | 10/10 |
| Final Exercise 6 reconciliation | 11/11 |
| Alembic revision | `97e9fa1b8428` |

The cloud pipeline used GitHub OIDC and temporary AWS credentials, automated tests and security scans, immutable ECR image publishing, migration compatibility checks and restricted Systems Manager deployment. Operational exercises demonstrated encrypted PostgreSQL backups, isolated restoration, application-image rollback, database preservation, centralized logs and CloudTrail audit correlation.

The accepted Phase 9 commit was `92d1c8b33ba03e0b060749b44367ba76c21622c3`. Exercise 6 closed at infrastructure commit `e9e9109d260eab228a1dd2c045bb425a1a9e3b71`. These are historical acceptance references, not a claim that subsequent commits have been tested.

## 6. Cloud architecture and lifecycle

See [Cloud architecture](docs/architecture/cloud-architecture.md) for the deployed topology and security boundaries.

The temporary AWS environment used a single EC2 host with Docker Compose, PostgreSQL and Caddy HTTPS. Access was restricted to authorized Systems Manager port forwarding, with no public inbound security group rules. The database and API were not published directly to the host network.

The project recovered from unintended EC2 replacement and subsequent ECR rollback artifact loss. Preventive measures included Terraform lifecycle safeguards, a pinned AMI, independent database backups and temporary ECR retention adjustment. The original fictional records lost during replacement were not recovered; replacement fictional records were created for acceptance testing.

**Reported AWS cost at Exercise 6 closure:** $1.26 against a $25 target before credits. Final settled billing remains pending.

**Current hosting status:** EC2 stopped. Mandatory project-owned AWS teardown, temporary certificate trust removal and final Git integration remain outstanding. Do not restart or apply Terraform merely to view the project.

## 7. Security and residual risk

Historical Phase 9 findings (not a new scan):

| Assessment | Total | Priority |
|---|---:|---:|
| Semgrep SAST | 8 | 0 |
| pip-audit requirements | 0 | 0 |
| pip-audit installed environment | 12 | 0 |
| Trivy filesystem | 0 | 0 |
| Trivy Terraform | 0 | 0 |
| Trivy Docker configuration | 1 | 0 |
| Trivy container | 202 | 51 |
| Committed source secret findings | 0 | 0 |

Semgrep also recorded 13 scan errors. Security remediation was deferred by project decision; container scanning remained informational. Passing CI does not establish absence of vulnerabilities or complete scan coverage.

Controls demonstrated include non-root application execution, input validation, template escaping, restricted ingress, IAM role separation, temporary credentials, encrypted storage and backups, HTTPS, and sensitive artifact exclusion. See [security findings](docs/runbooks/security-findings.md) and [security policy](docs/security/security-policy.md).

Do not commit credentials, cloud environment files, Terraform state or plans, private keys, database archives or unredacted operational evidence. The deployment was not designed for production-grade high availability or comprehensive disaster recovery.

## 8. Roadmap and closure

Phases 1–9 (development environment, Git, application, containers, security CI, local Kubernetes, Terraform, frontend, persistence and local MVP) are complete. Phase 10 Exercises 1–6 (AWS foundation, deployment, HTTPS, CI/CD and operational acceptance) are complete. Exercise 7 remains in progress: preserve independent evidence, disable deployment automation, review ownership, destroy project infrastructure and its dedicated backend, remove temporary CA trust, verify billing and integrate final documentation into `main`.

No additional application development or extended hosting is planned. Local source and testing remain available after cloud teardown.