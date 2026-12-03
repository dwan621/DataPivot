from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.models import User
from app.modules.workflow.executors import NodeExecutor, default_registry
from app.modules.workflow.realtime import realtime_manager
from app.modules.workflow.schemas import (
    NodeRunRead,
    RunRequest,
    ValidateResponse,
    WorkflowCreate,
    WorkflowList,
    WorkflowRead,
    WorkflowRunList,
    WorkflowRunRead,
    WorkflowStatusUpdate,
    WorkflowUpdate,
)
from app.modules.workflow.service import WorkflowService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/workflows", tags=["workflow"])
run_router = APIRouter(prefix="/workflow-runs", tags=["workflow"])

ReadUser = Annotated[User, Depends(require_permission("ops:read"))]
WriteUser = Annotated[User, Depends(require_permission("dev:write"))]

Registry = dict[str, NodeExecutor]


def get_executor_registry() -> Registry:
    return default_registry()


RegistryDep = Annotated[Registry, Depends(get_executor_registry)]


def get_service(db: DbDep) -> WorkflowService:
    return WorkflowService(db)


ServiceDep = Annotated[WorkflowService, Depends(get_service)]


def _audit(
    db: DbDep,
    actor: User,
    request: Request,
    action: str,
    resource_id: str,
    after: dict | None = None,
) -> None:
    AuditService(db).record(
        actor_type="user",
        actor_id=str(actor.id),
        action=action,
        resource_type="workflow",
        resource_id=resource_id,
        after=after,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )


@router.get("", response_model=WorkflowList)
def list_workflows(
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> WorkflowList:
    items, total = service.list_workflows(page_size, (page - 1) * page_size)
    return WorkflowList(
        items=[WorkflowRead.model_validate(item) for item in items], total=total
    )


@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    user: WriteUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> WorkflowRead:
    workflow = service.create_workflow(payload)
    _audit(
        db, user, request, "workflow.create", str(workflow.id), {"code": workflow.code}
    )
    return WorkflowRead.model_validate(workflow)


@router.get("/{workflow_id}", response_model=WorkflowRead)
def get_workflow(
    workflow_id: str, _: ReadUser, service: ServiceDep
) -> WorkflowRead:
    return WorkflowRead.model_validate(service.get_workflow(workflow_id))


@router.put("/{workflow_id}", response_model=WorkflowRead)
def update_workflow(
    workflow_id: str,
    payload: WorkflowUpdate,
    user: WriteUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> WorkflowRead:
    workflow = service.update_workflow(workflow_id, payload)
    _audit(db, user, request, "workflow.update", workflow_id)
    return WorkflowRead.model_validate(workflow)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(
    workflow_id: str,
    user: WriteUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> None:
    service.delete_workflow(workflow_id)
    _audit(db, user, request, "workflow.delete", workflow_id)


@router.post("/{workflow_id}/validate", response_model=ValidateResponse)
def validate_workflow(
    workflow_id: str, _: ReadUser, service: ServiceDep
) -> ValidateResponse:
    workflow = service.get_workflow(workflow_id)
    return ValidateResponse(valid=True, order=service.validate(workflow))


@router.post("/{workflow_id}/status", response_model=WorkflowRead)
def set_workflow_status(
    workflow_id: str,
    payload: WorkflowStatusUpdate,
    user: WriteUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> WorkflowRead:
    workflow = service.set_status(workflow_id, payload.status)
    _audit(
        db,
        user,
        request,
        "workflow.status",
        workflow_id,
        {"status": workflow.status},
    )
    return WorkflowRead.model_validate(workflow)


@router.post("/{workflow_id}/run", response_model=WorkflowRunRead)
def run_workflow(
    workflow_id: str,
    payload: RunRequest,
    user: WriteUser,
    service: ServiceDep,
    registry: RegistryDep,
    db: DbDep,
    request: Request,
) -> WorkflowRunRead:
    workflow = service.get_workflow(workflow_id)
    run = service.run(workflow, payload.params, registry, user)
    _audit(
        db,
        user,
        request,
        "workflow.run",
        workflow_id,
        {"run_id": str(run.id), "status": run.status},
    )
    return WorkflowRunRead.model_validate(run)


@router.get("/{workflow_id}/runs", response_model=WorkflowRunList)
def list_workflow_runs(
    workflow_id: str,
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> WorkflowRunList:
    items, total = service.list_runs(
        workflow_id, page_size, (page - 1) * page_size
    )
    return WorkflowRunList(
        items=[WorkflowRunRead.model_validate(item) for item in items], total=total
    )


@run_router.get("/{run_id}", response_model=WorkflowRunRead)
def get_workflow_run(
    run_id: str, _: ReadUser, service: ServiceDep
) -> WorkflowRunRead:
    return WorkflowRunRead.model_validate(service.get_run(run_id))


@router.post("/{workflow_id}/realtime/start", response_model=WorkflowRunRead)
def start_realtime(
    workflow_id: str,
    user: WriteUser,
    service: ServiceDep,
    registry: RegistryDep,
    db: DbDep,
    request: Request,
) -> WorkflowRunRead:
    workflow = service.get_workflow(workflow_id)
    run = realtime_manager.start(db, workflow, registry)
    _audit(
        db, user, request, "workflow.realtime_start", workflow_id,
        {"run_id": str(run.id)},
    )
    return WorkflowRunRead.model_validate(run)


@router.post("/{workflow_id}/realtime/stop", response_model=WorkflowRead)
def stop_realtime(
    workflow_id: str,
    user: WriteUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> WorkflowRead:
    workflow = service.get_workflow(workflow_id)
    workflow = realtime_manager.stop(db, workflow)
    _audit(db, user, request, "workflow.realtime_stop", workflow_id)
    return WorkflowRead.model_validate(workflow)


@router.post("/{workflow_id}/realtime/tick", response_model=NodeRunRead)
def tick_realtime(
    workflow_id: str,
    _: WriteUser,
    service: ServiceDep,
    registry: RegistryDep,
    db: DbDep,
) -> NodeRunRead:
    workflow = service.get_workflow(workflow_id)
    node_run = realtime_manager.tick(db, workflow, registry)
    return NodeRunRead.model_validate(node_run)


@router.get("/{workflow_id}/realtime/status")
def realtime_status(
    workflow_id: str, _: ReadUser, service: ServiceDep, db: DbDep
) -> dict:
    workflow = service.get_workflow(workflow_id)
    return realtime_manager.status(db, workflow)
