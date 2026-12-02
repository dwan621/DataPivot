from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.dashboard.schemas import DashboardResponse
from app.modules.metrics.schemas import MetricQueryRequest
from app.modules.metrics.service import MetricService

CARD_METRICS = [
    "contract_amount",
    "output_value",
    "revenue",
    "gross_margin",
    "collection_rate",
    "in_progress_count",
    "suspended_count",
]

WIDGETS: list[dict[str, Any]] = [
    {
        "title": "合同额趋势",
        "chart_type": "line",
        "metric_code": "contract_amount",
        "dimensions": ["stat_month"],
    },
    {
        "title": "区域合同额分布",
        "chart_type": "bar",
        "metric_code": "contract_amount",
        "dimensions": ["region"],
    },
    {
        "title": "业务线合同额分布",
        "chart_type": "bar",
        "metric_code": "contract_amount",
        "dimensions": ["business_line"],
    },
    {
        "title": "产值趋势",
        "chart_type": "line",
        "metric_code": "output_value",
        "dimensions": ["stat_month"],
    },
]


def _month_start(value: date, offset: int) -> date:
    total = value.year * 12 + (value.month - 1) + offset
    return date(total // 12, total % 12 + 1, 1)


def _query_window(
    start: date | None = None, end: date | None = None
) -> tuple[date, date]:
    today = date.today()
    window_start = start or _month_start(today, -11)
    window_end = end or _month_start(today, 1)
    if window_start > window_end:
        window_start, window_end = window_end, window_start
    return window_start, window_end


class DashboardService:
    def __init__(self, db: Session | None) -> None:
        self.db = db

    def project_ops(
        self,
        filters: dict | None = None,
        user: User | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> DashboardResponse:
        cards: dict[str, float | int | None] = {code: None for code in CARD_METRICS}
        widgets: list[dict[str, Any]] = [dict(widget, data=None, error=None) for widget in WIDGETS]
        if self.db is not None:
            start, end = _query_window(start, end)
            service = MetricService(self.db, DorisClient(get_settings()))
            card_filters = {
                "in_progress_count": {"project_status": "in_progress"},
                "suspended_count": {"project_status": "suspended"},
            }
            for code in CARD_METRICS:
                metric_code = "project_count" if code.endswith("_count") else code
                try:
                    result = service.query(
                        metric_code,
                        MetricQueryRequest(
                            dimensions=[],
                            filters=card_filters.get(code, {}),
                            start=start,
                            end=end,
                        ),
                        user,
                    )
                    if result.rows:
                        value = result.rows[-1][-1]
                        if isinstance(value, (int, float, Decimal)):
                            cards[code] = float(value)
                except Exception:
                    cards[code] = None
            for widget in widgets:
                try:
                    result = service.query(
                        widget["metric_code"],
                        MetricQueryRequest(
                            dimensions=list(widget["dimensions"]),
                            filters={},
                            start=start,
                            end=end,
                        ),
                        user,
                    )
                    widget["data"] = {
                        "columns": result.columns,
                        "rows": result.rows,
                    }
                except Exception as exc:
                    widget["error"] = str(exc)
        return DashboardResponse(
            code="project-ops",
            name="通信工程项目经营",
            cards=cards,
            widgets=widgets,
            generated_at=datetime.now(UTC),
        )
