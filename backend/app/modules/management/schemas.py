import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DataLakeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    datasource_id: uuid.UUID
    type: str = Field(default="doris", max_length=32)
    description: str | None = Field(default=None, max_length=512)


class DataLakeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    datasource_id: uuid.UUID
    type: str
    description: str | None
    status: str
    created_at: datetime
