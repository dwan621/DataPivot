from __future__ import annotations


class EvidenceError(ValueError):
    pass


def validate_diagnosis(root_cause: dict, evidence_ids: set[str]) -> None:
    if root_cause.get("is_hypothesis"):
        return
    cited = root_cause.get("evidence_ids") or []
    if not cited:
        raise EvidenceError("根因结论必须绑定证据")
    missing = set(cited) - evidence_ids
    if missing:
        raise EvidenceError(f"证据不存在: {', '.join(sorted(missing))}")
