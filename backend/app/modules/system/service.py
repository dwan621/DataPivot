from __future__ import annotations

from typing import Any

from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import SystemSetting
from app.modules.system.schemas import EnvironmentInfo, RuntimeSettings

RUNTIME_KEY = "runtime"
RUNTIME_DEFAULTS: dict[str, Any] = {
    "sla_hours": 24,
    "ingestion_batch_size": 5000,
    "preview_limit": 200,
    "service_rate_limit_default": 60,
}


class SystemSettingService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    def runtime(self) -> RuntimeSettings:
        record = self.db.get(SystemSetting, RUNTIME_KEY)
        values = dict(RUNTIME_DEFAULTS)
        if record is not None:
            values.update(record.value)
        return RuntimeSettings(**values)

    def update_runtime(
        self, values: RuntimeSettings, updated_by: str
    ) -> RuntimeSettings:
        record = self.db.get(SystemSetting, RUNTIME_KEY)
        payload = values.model_dump()
        if record is None:
            record = SystemSetting(
                key=RUNTIME_KEY,
                value=payload,
                description="运行时参数",
                updated_by=updated_by,
            )
            self.db.add(record)
        else:
            record.value = payload
            record.updated_by = updated_by
        self.db.commit()
        return RuntimeSettings(**payload)

    def environment(self) -> EnvironmentInfo:
        url = make_url(self.settings.database_url)
        return EnvironmentInfo(
            app_env=self.settings.app_env,
            app_version=self.settings.app_version,
            scheduler_adapter=self.settings.scheduler_adapter,
            object_store=self.settings.object_store,
            doris_host=self.settings.doris_host,
            doris_port=self.settings.doris_port,
            doris_database=self.settings.doris_database,
            ds_api_url=self.settings.ds_api_url,
            ds_project_name=self.settings.ds_project_name,
            minio_endpoint=self.settings.minio_endpoint,
            minio_bucket=self.settings.minio_bucket,
            database_host=url.host or "",
            database_name=url.database or "",
        )
