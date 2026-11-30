import pytest

from app.modules.agent.evidence import EvidenceError, validate_diagnosis


def test_root_cause_requires_evidence():
    with pytest.raises(EvidenceError):
        validate_diagnosis({"statement": "root cause", "evidence_ids": []}, set())


def test_root_cause_rejects_missing_evidence_id():
    with pytest.raises(EvidenceError):
        validate_diagnosis(
            {"statement": "root cause", "evidence_ids": ["missing"]}, {"present"}
        )


def test_hypothesis_may_omit_evidence():
    validate_diagnosis({"statement": "maybe", "is_hypothesis": True}, set())
