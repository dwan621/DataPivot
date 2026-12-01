from pydantic import BaseModel, Field


class RuntimeSettings(BaseModel):
    sla_hours: int = Field(default=24, ge=1, le=720)
    ingestion_batch_size: int = Field(default=5000, ge=100, le=100000)
    preview_limit: int = Field(default=200, ge=10, le=1000)
    service_rate_limit_default: int = Field(default=60, ge=1, le=10000)


class EnvironmentInfo(BaseModel):
    app_env: str
    app_version: str
    scheduler_adapter: str
    object_store: str
    doris_host: str
    doris_port: int
    doris_database: str
    ds_api_url: str
    ds_project_name: str
    minio_endpoint: str
    minio_bucket: str
    database_host: str
    database_name: str


class SystemSettingsRead(BaseModel):
    runtime: RuntimeSettings
    environment: EnvironmentInfo
