from app.config import get_settings
from app.db import get_session_factory
from app.integrations.doris import DorisClient
from app.integrations.scheduler.local import LocalSchedulerAdapter
from app.modules.warehouse.service import EtlService
from app.workers.celery_app import celery_app


@celery_app.task(name="etl.run_task")
def run_etl_task(task_id: str) -> str:
    with get_session_factory()() as db:
        doris = DorisClient(get_settings())
        service = EtlService(db, doris, LocalSchedulerAdapter(db, doris))
        run = service.run(task_id)
        return str(run.id)
