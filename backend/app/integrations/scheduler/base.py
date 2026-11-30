from typing import Protocol

from app.modules.warehouse.models import SchedulerRun, SchedulerWorkflow


class SchedulerAdapter(Protocol):
    name: str

    def publish(self, workflow: SchedulerWorkflow) -> str: ...

    def trigger(self, workflow_id: str, params: dict) -> SchedulerRun: ...
