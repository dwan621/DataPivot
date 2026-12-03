from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.governance.quality_tasks import QUALITY_TEMPLATES, QualityTaskService
from app.modules.governance.schemas import (
    QualityIssueCreate,
    QualityIssueDataCreate,
    QualityIssueDataRead,
    QualityIssueRead,
    QualityRuleResultRead,
    QualityTaskCreate,
    QualityTaskRead,
    QualityTaskRunRead,
    SpecialTaskCreate,
    SpecialTaskRead,
    WhitelistCreate,
    WhitelistRead,
    WhitelistReview,
)
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/quality", tags=["quality"])

ReadUser = Annotated[User, Depends(require_permission("ops:read"))]
WriteUser = Annotated[User, Depends(require_permission("governance:write"))]


def get_doris_client() -> DorisClient:
    return DorisClient(get_settings())


def get_service(
    db: DbDep, doris: Annotated[DorisClient, Depends(get_doris_client)]
) -> QualityTaskService:
    return QualityTaskService(db, doris)


ServiceDep = Annotated[QualityTaskService, Depends(get_service)]


@router.get("/templates")
def list_templates(_: ReadUser) -> list[dict]:
    return QUALITY_TEMPLATES


@router.get("/tasks", response_model=list[QualityTaskRead])
def list_tasks(_: ReadUser, service: ServiceDep) -> list[QualityTaskRead]:
    return [QualityTaskRead.model_validate(item) for item in service.list_tasks()]


@router.post("/tasks", response_model=QualityTaskRead, status_code=status.HTTP_201_CREATED)
def create_task(payload: QualityTaskCreate, _: WriteUser, service: ServiceDep) -> QualityTaskRead:
    return QualityTaskRead.model_validate(service.create_task(payload))


@router.post("/tasks/{task_id}/status", response_model=QualityTaskRead)
def set_task_status(
    task_id: str, enabled: bool, _: WriteUser, service: ServiceDep
) -> QualityTaskRead:
    return QualityTaskRead.model_validate(service.set_status(task_id, enabled))


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_task(task_id)


@router.post("/tasks/{task_id}/run", response_model=QualityTaskRunRead)
def run_task(task_id: str, _: WriteUser, service: ServiceDep) -> QualityTaskRunRead:
    return QualityTaskRunRead.model_validate(service.run_task(task_id))


@router.get("/tasks/{task_id}/runs", response_model=list[QualityTaskRunRead])
def list_runs(task_id: str, _: ReadUser, service: ServiceDep) -> list[QualityTaskRunRead]:
    return [QualityTaskRunRead.model_validate(item) for item in service.list_runs(task_id)]


@router.get("/task-runs/{run_id}", response_model=QualityTaskRunRead)
def get_run(run_id: str, _: ReadUser, service: ServiceDep) -> QualityTaskRunRead:
    return QualityTaskRunRead.model_validate(service.get_run(run_id))


@router.get("/task-runs/{run_id}/results", response_model=list[QualityRuleResultRead])
def list_run_results(run_id: str, _: ReadUser, service: ServiceDep) -> list[QualityRuleResultRead]:
    return [QualityRuleResultRead.model_validate(item) for item in service.list_run_results(run_id)]


@router.get("/issues", response_model=list[QualityIssueRead])
def list_issues(_: ReadUser, service: ServiceDep) -> list[QualityIssueRead]:
    return [QualityIssueRead.model_validate(item) for item in service.list_issues()]


@router.post("/issues", response_model=QualityIssueRead, status_code=status.HTTP_201_CREATED)
def create_issue(
    payload: QualityIssueCreate, _: WriteUser, service: ServiceDep
) -> QualityIssueRead:
    return QualityIssueRead.model_validate(service.create_issue(payload))


@router.post("/issues/{issue_id}/data", response_model=QualityIssueDataRead)
def add_issue_data(
    issue_id: str, payload: QualityIssueDataCreate, _: WriteUser, service: ServiceDep
) -> QualityIssueDataRead:
    return QualityIssueDataRead.model_validate(
        service.add_issue_data(
            issue_id, payload.file_asset_id, payload.rows, payload.mismatched_rows
        )
    )


@router.post("/issues/{issue_id}/whitelist", response_model=WhitelistRead)
def request_whitelist(
    issue_id: str, payload: WhitelistCreate, _: WriteUser, service: ServiceDep
) -> WhitelistRead:
    return WhitelistRead.model_validate(service.request_whitelist(issue_id, payload.reason))


@router.post("/whitelists/{whitelist_id}/review", response_model=WhitelistRead)
def review_whitelist(
    whitelist_id: str, payload: WhitelistReview, _: WriteUser, service: ServiceDep
) -> WhitelistRead:
    return WhitelistRead.model_validate(service.review_whitelist(whitelist_id, payload.approved))


@router.post("/issues/{issue_id}/archive", response_model=QualityIssueRead)
def archive_issue(issue_id: str, _: WriteUser, service: ServiceDep) -> QualityIssueRead:
    return QualityIssueRead.model_validate(service.archive_issue(issue_id))


@router.get("/special-tasks", response_model=list[SpecialTaskRead])
def list_special_tasks(_: ReadUser, service: ServiceDep) -> list[SpecialTaskRead]:
    return [SpecialTaskRead.model_validate(item) for item in service.list_special_tasks()]


@router.post("/special-tasks", response_model=SpecialTaskRead, status_code=status.HTTP_201_CREATED)
def create_special_task(
    payload: SpecialTaskCreate, _: WriteUser, service: ServiceDep
) -> SpecialTaskRead:
    return SpecialTaskRead.model_validate(service.create_special_task(payload))
