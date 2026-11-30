from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["dev", "test", "prod"] = "dev"
    app_version: str = "0.1.0"
    secret_key: str = Field(min_length=32)

    database_url: str = "postgresql+psycopg://datapivot:datapivot@localhost:5432/datapivot"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 7

    doris_host: str = "localhost"
    doris_port: int = 9030
    doris_http_port: int = 8030
    doris_be_http_port: int = 8040
    doris_user: str = "root"
    doris_password: str = ""
    doris_database: str = "datapivot"

    mysql_source_url: str = ""

    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = ""
    minio_secret_key: str = ""
    minio_bucket: str = "datapivot"
    minio_enabled: bool = False

    scheduler_adapter: Literal["local", "ds"] = "local"
    object_store: Literal["local", "minio"] = "local"
    object_store_root: str = "var/object_store"

    ds_api_url: str = "http://localhost:12345"
    ds_username: str = "admin"
    ds_password: str = "dolphinscheduler123"
    ds_project_name: str = "datapivot"
    ds_project_code: str = ""
    ds_datasource_id: int = 1
    ds_tenant: str = "default"
    ds_worker_group: str = "default"
    ds_timeout_s: int = 30

    embedding_dim: int = 1536
    model_daily_call_limit: int = 1000
    model_daily_token_limit: int = 200000
    qa_demo_fallback: bool = True

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if len(value.strip()) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
