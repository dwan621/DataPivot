from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.governance.schemas import (
    QualityResultRead,
    QualityRuleCreate,
    QualityRuleRead,
    QualityRuleUpdate,
    StandardDictCreate,
    StandardDictRead,
    StandardDictUpdate,
)
from app.modules.governance.service import GovernanceService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["governance"])

WriteUser = Annotated[User, Depends(require_permission("governance:write"))]
ReadUser = Annotated[User, Depends(require_permission("ops:read"))]


def get_governance_service(db: DbDep) -> GovernanceService:
    return GovernanceService(db, DorisClient(get_settings()))


ServiceDep = Annotated[GovernanceService, Depends(get_governance_service)]


@router.post(
    "/quality/rules",
    response_model=QualityRuleRead,
    status_code=status.HTTP_201_CREATED,
)
def create_rule(payload: QualityRuleCreate, _: WriteUser, service: ServiceDep) -> QualityRuleRead:
    return QualityRuleRead.model_validate(service.create_rule(payload))


@router.get("/quality/rules", response_model=list[QualityRuleRead])
def list_rules(
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[QualityRuleRead]:
    items, _total = service.list_rules(limit=page_size, offset=(page - 1) * page_size)
    return [QualityRuleRead.model_validate(item) for item in items]


@router.put("/quality/rules/{rule_id}", response_model=QualityRuleRead)
def update_rule(
    rule_id: str, payload: QualityRuleUpdate, _: WriteUser, service: ServiceDep
) -> QualityRuleRead:
    return QualityRuleRead.model_validate(service.update_rule(rule_id, payload))


@router.delete("/quality/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_rule(rule_id)


@router.post("/quality/rules/{rule_id}/run", response_model=QualityResultRead)
def run_rule(rule_id: str, _: WriteUser, service: ServiceDep) -> QualityResultRead:
    return QualityResultRead.model_validate(service.run_rule(rule_id))


@router.get("/quality/results", response_model=list[QualityResultRead])
def list_results(
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[QualityResultRead]:
    items, _total = service.list_results(limit=page_size, offset=(page - 1) * page_size)
    return [QualityResultRead.model_validate(item) for item in items]


@router.post(
    "/standards/dicts",
    response_model=StandardDictRead,
    status_code=status.HTTP_201_CREATED,
)
def create_dict(payload: StandardDictCreate, _: WriteUser, service: ServiceDep) -> StandardDictRead:
    return StandardDictRead.model_validate(service.create_dict(payload))


@router.get("/standards/dicts", response_model=list[StandardDictRead])
def list_dicts(_: ReadUser, service: ServiceDep) -> list[StandardDictRead]:
    return [StandardDictRead.model_validate(item) for item in service.list_dicts()]


@router.put("/standards/dicts/{dict_id}", response_model=StandardDictRead)
def update_dict(
    dict_id: str, payload: StandardDictUpdate, _: WriteUser, service: ServiceDep
) -> StandardDictRead:
    return StandardDictRead.model_validate(service.update_dict(dict_id, payload))


@router.delete("/standards/dicts/{dict_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dict(dict_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_dict(dict_id)
