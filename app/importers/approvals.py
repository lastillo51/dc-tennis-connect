"""Validate reviewed DPR facility import approvals."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
)


class FacilityApproval(BaseModel):
    """Evidence-backed public-access approval."""

    model_config = ConfigDict(extra="forbid")

    source_identifier: str = Field(
        pattern=r"^DPR_[0-9]+$",
        max_length=200,
    )
    public_access: Literal[True]
    evidence_url: HttpUrl
    verified_at: datetime

    @field_validator("evidence_url")
    @classmethod
    def validate_evidence_url(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https":
            raise ValueError("Approval evidence must use HTTPS")

        if len(str(value)) > 1000:
            raise ValueError("Evidence URL exceeds storage limit")

        return value

    @field_validator("verified_at")
    @classmethod
    def validate_verified_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Approval timestamp must be timezone-aware")

        if value > datetime.now(timezone.utc):
            raise ValueError("Approval timestamp cannot be in the future")

        return value


class ApprovalManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    source_name: Literal["dcgis-dpr-parks"]
    approved_facilities: list[FacilityApproval]


def load_approvals(path: Path) -> ApprovalManifest:
    """Load an approval manifest and reject duplicate identities."""

    data = json.loads(path.read_text(encoding="utf-8"))
    manifest = ApprovalManifest.model_validate(data)

    identifiers = [
        approval.source_identifier
        for approval in manifest.approved_facilities
    ]

    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate approval identifiers")

    return manifest