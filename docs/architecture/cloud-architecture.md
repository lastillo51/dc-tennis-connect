# DC Tennis Connect — Final Cloud Architecture

**Document status:** Exercise 7B reconciliation, December 27, 2026. Historical deployed architecture accepted in Exercise 6; EC2 stopped and decommissioning pending. This document supersedes earlier planning assumptions about the cloud deployment, not the detailed local component runbooks.

## 1. Architecture decisions

The project used a temporary, restricted AWS deployment in `us-east-1` to demonstrate marketable DevSecOps competencies without the cost of continuous hosting, a managed Kubernetes cluster, public load balancer or separate managed database. Local kind Kubernetes was a separate learning exercise. The application uses FastAPI, server-rendered Jinja2 pages and JavaScript, SQLAlchemy/Psycopg and PostgreSQL 17. Alembic manages schema revisions; the accepted revision is `97e9fa1b8428`.

## 2. Deployed topology

```mermaid
flowchart TD
    DEV[Development VM / AWS CLI]
    BROWSER[Dedicated Firefox profile]
    GH[GitHub Actions]
    STS[OIDC / AWS STS]
    SSM[AWS Systems Manager]
    ECR[Amazon ECR]
    STATE[S3 remote state]
    BACKUP[S3 encrypted backups]
    PARAM[Parameter Store SecureString]
    CW[CloudWatch Logs]
    CT[CloudTrail event history]
    DEV -->|IAM Identity Center| SSM
    DEV -->|Terraform| STATE
    BROWSER -->|HTTPS localhost 18443| SSM
    GH -->|Federated identity| STS
    STS -->|Publish| ECR
    STS -->|Restricted command| SSM
    subgraph VPC[AWS VPC - no inbound security group rules]
        subgraph EC2[EC2 - Docker Compose]
            PROXY[Caddy - loopback 8443 to 443]
            API[FastAPI - internal 8000]
            DB[PostgreSQL 17 - internal 5432]
            EBS[Encrypted EBS / persistent volumes]
            PROXY --> API
            API --> DB
            DB --> EBS
            PROXY --> EBS
        end
    end
    SSM -->|Port forwarding| PROXY
    SSM -->|Controlled release| API
    ECR -->|Digest-pinned image pull| API
    PARAM -->|Protected runtime configuration| EC2
    DB -->|Logical backup| BACKUP
    API --> CW
    DB --> CW
    PROXY --> CW
    STS -.-> CT
    SSM -.-> CT
    ECR -.-> CT
```

The diagram is logical: AWS API calls and the SSM tunnel use authenticated service connections, not public inbound access to EC2. CloudTrail records management events; it is not an inline network component.

## 3. Infrastructure and trust boundaries

| Component | Responsibility |
|---|---|
| VPC, subnet, routing, internet gateway | Network foundation and required outbound service connectivity |
| Security group | No inbound rules in the accepted deployment |
| EC2 | Single temporary container host, managed through SSM |
| EBS | Encrypted 25 GiB root storage in the recovered deployment |
| ECR | Immutable application artifacts and lifecycle retention |
| S3 remote state | Terraform state and configured locking; separate from application backup data |
| S3 backup storage | Encrypted logical backups, checksums and recovery artifacts |
| IAM Identity Center | Administrative access using SSO |
| EC2 workload role | Scoped runtime access to ECR, SSM, configuration, backup and logging operations |
| GitHub deployment role | Repository/branch-scoped OIDC federation, ECR publishing and restricted SSM deployment |
| Parameter Store | SecureString database credential; protected runtime environment |
| CloudWatch | API, PostgreSQL and Caddy logs; seven-day retention |
| CloudTrail | Management-event correlation for STS, ECR and SSM |

Administrative and workload permissions are separate. The EC2 role was observed to lack `logs:FilterLogEvents`; administrative log retrieval succeeded through SSO. No permanent AWS access keys were required for the GitHub deployment workflow.

## 4. Container and application architecture

| Service | Exposure | Persistence / function |
|---|---|---|
| Caddy (`proxy`) | `127.0.0.1:8443` mapped to container HTTPS 443 | TLS termination, reverse proxy; persistent Caddy data/config |
| FastAPI (`api`) | Internal port 8000 | Non-root application runtime, API and web routes |
| PostgreSQL (`db`) | Internal port 5432 | Persistent PostgreSQL data volume |

The frontend Docker network uses the trusted Caddy address `172.30.50.10`; the database network is internal. Proxy trust is restricted to the configured proxy rather than arbitrary external forwarded headers. The API and database have no published host ports. The dedicated Firefox profile trusted the project Caddy CA; the workstation used `https://localhost:18443` through SSM forwarding to EC2 loopback port 8443. This is private trust, not publicly trusted HTTPS hosting.

Application routes use shared services, Pydantic validation and SQLAlchemy persistence. Court, source and logical-unit records support court discovery; player/profile, community booking and match request records support coordination. Conflict checks and match lifecycle rules protect scheduling consistency. The accepted dataset contained three facilities and sixteen logical units. Public-source information is distinct from voluntary bookings and does not establish real-time occupancy.

## 5. CI/CD and artifact flow

1. GitHub Actions runs application tests, dependency checks and Semgrep SAST.
2. The publishing job obtains temporary AWS credentials through OIDC and STS, authenticates to ECR and builds the Linux AMD64 cloud image.
3. The image's Alembic head is checked against `97e9fa1b8428`; Trivy vulnerability findings are informational under the deferred-remediation policy.
4. The image is published with a unique commit/run/attempt tag; its registry digest becomes the deployment reference.
5. Explicit deployment authorization invokes the restricted SSM document. The release script performs backup, migration compatibility and health checks.
6. Post-release smoke tests verify trusted HTTPS, frontend assets and existing application workflows. CloudTrail correlates the federated publishing/deployment sessions, ECR publication and SSM command.

The successful end-to-end run was `51505993781`, associated with source revision `371a661ce13dffba4515d26c6326cd78cf58fe1a`. Manual-only deployment authorization was restored after testing. Exercise 7 requires disabling and archiving the workflow before resource destruction; this document does not claim that action has already occurred.

## 6. Recovery architecture and lessons

**Database recovery:** PostgreSQL custom-format logical archives were uploaded to encrypted S3 storage and downloaded to protected local storage. SHA-256 checksums verified integrity. A separate temporary restoration database was used to verify archive readability, migration revision, table inventories and counts without overwriting the operational database. This is not row-by-row equivalence or continuous point-in-time recovery.

**Infrastructure incident:** A Terraform replacement triggered by public IP association reconciliation removed the original runtime storage. The application and approved court dataset were reconstructed; original fictional records were unavailable. Safeguards included `prevent_destroy`, a pinned AMI, a narrowly scoped public-IP lifecycle exception and explicit plan review. Normal EC2 stop/start operations were kept separate from Terraform apply.

**Artifact incident:** The original five-entry ECR lifecycle policy was the likely contributor to loss of a previous rollback image. OCI indexes and associated manifests complicate release-count retention. The cached AMD64 image was recovered from EC2, verified, exported, checksum-protected and republished. The temporary retention count was increased to twenty, creating intentional Terraform drift. The recovered registry digest is recorded in private operational evidence; it need not equal the original OCI index digest, and original attestations are not assumed preserved.

**Rollback:** The recovered previous application release was deployed without a database downgrade. Migration revision and record counts were preserved, and post-rollback functional checks passed. Final independent backup verification and audit correlation were accepted in Exercise 6.

## 7. Security posture and limitations

The deployment demonstrates least-privilege roles, federated credentials, restricted ingress, container network isolation, non-root execution, encrypted storage, protected configuration, HTTPS and auditability. Historical vulnerability findings and scan errors remain documented; remediation was deferred. Container scanning was informational. This single-host architecture does not provide high availability, production-grade disaster recovery or a public production security approval.

See [security findings](../runbooks/security-findings.md) and [security policy](../security/security-policy.md) for the historical assessment and decisions. Private evidence, state, credentials and backup archives must remain outside public Git history.

## 8. Lifecycle and cost

Exercise 6 closed with 11/11 final reconciliation checks, 10/10 rollback checks, 35/35 recovery checks, 16/16 continuous deployment checks and 20/20 safe-pause checks. The accepted infrastructure commit was `e9e9109d260eab228a1dd2c045bb425a1a9e3b71`. Reported AWS charges were $1.26 against a $25 target; final settled charges remain pending.

EC2 is stopped. Exercise 7 must preserve independent evidence, disable deployment automation, verify resource ownership and OIDC dependencies, review and execute destruction of exclusively project-owned application resources, preserve the final empty state, and remove the dedicated backend last. Temporary Firefox CA trust must be removed and residual resources and billing verified. The local application and unrelated AWS resources must remain intact.

Update this lifecycle section after verified teardown. Do not describe the infrastructure as destroyed until the actual destruction and residual-resource checks pass.