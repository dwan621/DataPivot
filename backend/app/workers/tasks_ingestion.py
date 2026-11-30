from app.config import get_settings
from app.db import get_session_factory
from app.integrations.doris import DorisClient
from app.modules.ingestion.service import IngestionService, build_source
from app.workers.celery_app import celery_app


@celery_app.task(name="ingestion.run_task")
def run_ingestion_task(task_id: str) -> str:
    with get_session_factory()() as db:
        service = IngestionService(db, build_source, DorisClient(get_settings()))
        run = service.run_task(task_id, "celery")
        return str(run.id)
