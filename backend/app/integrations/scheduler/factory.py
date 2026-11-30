from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.integrations.doris import DorisClient
from app.integrations.scheduler.base import SchedulerAdapter
from app.integrations.scheduler.dolphinscheduler import DolphinSchedulerAdapter
from app.integrations.scheduler.local import LocalSchedulerAdapter


def build_scheduler(
    db: Session,
    doris: DorisClient,
    settings: Settings | None = None,
) -> SchedulerAdapter:
    resolved = settings or get_settings()
    if resolved.scheduler_adapter == "ds":
        return DolphinSchedulerAdapter(db, resolved)
    return LocalSchedulerAdapter(db, doris)
