from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DashboardResponse(BaseModel):
    code: str
    name: str
    cards: dict[str, Any]
    widgets: list[dict[str, Any]]
    generated_at: datetime
