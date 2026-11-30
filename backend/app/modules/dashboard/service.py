from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.dashboard.schemas import DashboardResponse


class DashboardService:
    def __init__(self, db: Session | None) -> None:
        self.db = db

    def project_ops(self, filters: dict | None = None) -> DashboardResponse:
        cards = {
            "contract_amount": None,
            "output_value": None,
            "revenue": None,
            "gross_margin": None,
            "collection_rate": None,
            "in_progress_count": None,
            "overdue_count": None,
        }
        widgets = [
            {"title": "合同额趋势", "chart_type": "line", "metric_code": "contract_amount"},
            {"title": "区域分布", "chart_type": "bar", "metric_code": "contract_amount"},
            {"title": "业务线毛利率", "chart_type": "bar", "metric_code": "gross_margin"},
            {"title": "回款率", "chart_type": "line", "metric_code": "collection_rate"},
        ]
        return DashboardResponse(
            code="project-ops",
            name="通信工程项目经营",
            cards=cards,
            widgets=widgets,
            generated_at=datetime.now(UTC),
        )
