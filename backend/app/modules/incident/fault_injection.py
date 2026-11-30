from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.incident.models import Alert, Incident
from app.modules.incident.schemas import AlertCreate
from app.modules.incident.service import IncidentService

SCENARIOS: dict[str, dict] = {
    "job_failed": {
        "severity": "P1",
        "title": "回款采集任务失败",
        "source_id": "payment_ingestion",
        "detail": {
            "workflow": "payment_ingestion",
            "error": "Connection refused: mysql:3306",
            "last_success": "2026-11-29 02:00:00",
        },
    },
    "quality_failed": {
        "severity": "P1",
        "title": "回款金额非空校验失败",
        "source_id": "ods_payment",
        "detail": {
            "table": "ods_payment",
            "rule": "not_null(payment_amount)",
            "failed_rows": 120,
            "sample": [{"payment_id": "PAY000001", "payment_amount": None}],
        },
    },
    "freshness_breach": {
        "severity": "P2",
        "title": "回款宽表新鲜度超过 SLA",
        "source_id": "dws_project_monthly",
        "detail": {
            "table": "dws_project_monthly",
            "sla_hours": 24,
            "last_update": "2026-11-29 02:00:00",
        },
    },
    "metric_anomaly": {
        "severity": "P2",
        "title": "回款率环比异常下降",
        "source_id": "collection_rate",
        "detail": {
            "metric": "collection_rate",
            "current": 0.12,
            "baseline": 0.47,
            "change": -0.35,
        },
    },
}


class FaultInjectionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def inject(self, scenario: str) -> Incident:
        spec = SCENARIOS.get(scenario)
        if spec is None:
            raise ApiError("unknown_scenario", f"未知故障场景: {scenario}", status_code=400)
        return IncidentService(self.db).create_from_alert(
            AlertCreate(
                source_type=scenario,
                source_id=spec["source_id"],
                severity=spec["severity"],
                title=spec["title"],
                detail=spec["detail"],
            )
        )

    def reset(self) -> int:
        result = self.db.execute(
            delete(Incident).where(Incident.source_type.in_(SCENARIOS))
        )
        self.db.execute(delete(Alert).where(Alert.source_type.in_(SCENARIOS)))
        self.db.commit()
        return int(getattr(result, "rowcount", 0) or 0)
