"""Unit tests for DPR facility approval validation."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.importers.approvals import (
    FacilityApproval,
    load_approvals,
)


# ---------------------------------------------------------
# Test helpers
# ---------------------------------------------------------

def make_approval_data():
    """Return fictional, valid DPR approval data."""

    return {
        "source_identifier": "DPR_0713",
        "public_access": True,
        "evidence_url": "https://example.org/evidence",
        "verified_at": (
            datetime.now(timezone.utc) - timedelta(days=1)
        ),
    }


def write_manifest(path, approvals):
    """Write a fictional approval manifest for testing."""

    manifest = {
        "schema_version": 1,
        "source_name": "dcgis-dpr-parks",
        "approved_facilities": approvals,
    }

    path.write_text(
        json.dumps(
            manifest,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )


# ---------------------------------------------------------
# Approval manifest tests
# ---------------------------------------------------------

def test_empty_approval_manifest_is_valid(tmp_path):
    """An empty approval manifest must be accepted."""

    path = tmp_path / "approvals.json"

    write_manifest(path, [])

    manifest = load_approvals(path)

    assert manifest.approved_facilities == []


def test_duplicate_approvals_rejected(tmp_path):
    """Duplicate facility approvals must be rejected."""

    path = tmp_path / "approvals.json"

    approval = make_approval_data()

    write_manifest(
        path,
        [approval, approval],
    )

    with pytest.raises(
        ValueError,
        match="Duplicate approval identifiers",
    ):
        load_approvals(path)


def test_unknown_public_access_cannot_be_approved(tmp_path):
    """A facility without approved public access must be rejected."""

    path = tmp_path / "approvals.json"

    approval = make_approval_data()
    approval["public_access"] = False

    write_manifest(path, [approval])

    with pytest.raises(ValidationError):
        load_approvals(path)


# ---------------------------------------------------------
# Individual approval validation tests
# ---------------------------------------------------------

def test_valid_approval():
    """Valid approval evidence must be accepted."""

    approval = FacilityApproval.model_validate(
        make_approval_data()
    )

    assert approval.source_identifier == "DPR_0713"
    assert approval.public_access is True
    assert approval.evidence_url.scheme == "https"
    assert approval.verified_at.tzinfo is not None


def test_future_approval_rejected():
    """Future verification timestamps must be rejected."""

    data = make_approval_data()

    data["verified_at"] = (
        datetime.now(timezone.utc) + timedelta(days=1)
    )

    with pytest.raises(
        ValidationError,
        match="cannot be in the future",
    ):
        FacilityApproval.model_validate(data)


def test_naive_timestamp_rejected():
    """Verification timestamps must include timezone information."""

    data = make_approval_data()

    data["verified_at"] = datetime(
        2026,
        11,
        21,
        12,
        0,
    )

    with pytest.raises(
        ValidationError,
        match="timezone-aware",
    ):
        FacilityApproval.model_validate(data)


def test_http_evidence_rejected():
    """Approval evidence URLs must use HTTPS."""

    data = make_approval_data()

    data["evidence_url"] = (
        "http://example.org/evidence"
    )

    with pytest.raises(
        ValidationError,
        match="HTTPS",
    ):
        FacilityApproval.model_validate(data)


def test_oversized_evidence_rejected():
    """Evidence URLs exceeding storage limits must be rejected."""

    data = make_approval_data()

    data["evidence_url"] = (
        "https://example.org/" + "x" * 1100
    )

    with pytest.raises(
        ValidationError,
        match="storage limit",
    ):
        FacilityApproval.model_validate(data)


def test_unapproved_public_access_rejected():
    """Public access must be explicitly approved."""

    data = make_approval_data()

    data["public_access"] = False

    with pytest.raises(ValidationError):
        FacilityApproval.model_validate(data)


def test_invalid_source_identifier_rejected():
    """Source identifiers must follow the DPR naming convention."""

    data = make_approval_data()

    data["source_identifier"] = "INVALID_0713"

    with pytest.raises(ValidationError):
        FacilityApproval.model_validate(data)