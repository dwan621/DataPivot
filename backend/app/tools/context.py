from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ToolContext:
    db: Any
    allowed_tables: set[str]
    run_id: str | None = None
    doris: Any | None = None
