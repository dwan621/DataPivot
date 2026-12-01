from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status

from app.models import User
from app.modules.policy.schemas import (
    DataPolicyCreate,
    DataPolicyRead,
    DataPolicyUpdate,
)
from app.modules.policy.service import PolicyService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/data-policies", tags=["policy"])
AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def get_policy_service(db: DbDep) -> PolicyService:
    return PolicyService(db)


ServiceDep = Annotated[PolicyService, Depends(get_policy_service)]


@router.get("")
def list_policies(
    _: AdminUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> dict[str, Any]:
    items, total = service.list_policies(page_size, (page - 1) * page_size)
    return {
        "items": [DataPolicyRead.model_validate(item) for item in items],
        "total": total,
    }


@router.post("", response_model=DataPolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(
    payload: DataPolicyCreate, _: AdminUser, service: ServiceDep
) -> DataPolicyRead:
    return DataPolicyRead.model_validate(service.create(payload))


@router.put("/{policy_id}", response_model=DataPolicyRead)
def update_policy(
    policy_id: str,
    payload: DataPolicyUpdate,
    _: AdminUser,
    service: ServiceDep,
) -> DataPolicyRead:
    return DataPolicyRead.model_validate(service.update(policy_id, payload))


@router.delete("/{policy_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_policy(policy_id: str, _: AdminUser, service: ServiceDep) -> None:
    service.delete(policy_id)
