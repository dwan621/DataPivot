from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.modules.workbench.schemas import (
    FavoriteCreate,
    FavoriteRead,
    SearchResponse,
)
from app.modules.workbench.service import WorkbenchService
from app.security.current_user import CurrentUser, DbDep

router = APIRouter(tags=["workbench"])


def get_service(db: DbDep) -> WorkbenchService:
    return WorkbenchService(db)


ServiceDep = Annotated[WorkbenchService, Depends(get_service)]


@router.get("/favorites", response_model=list[FavoriteRead])
def list_favorites(user: CurrentUser, service: ServiceDep) -> list[FavoriteRead]:
    return [
        FavoriteRead.model_validate(item) for item in service.list_favorites(user)
    ]


@router.post(
    "/favorites", response_model=FavoriteRead, status_code=status.HTTP_201_CREATED
)
def add_favorite(
    payload: FavoriteCreate, user: CurrentUser, service: ServiceDep
) -> FavoriteRead:
    return FavoriteRead.model_validate(service.add_favorite(user, payload))


@router.delete("/favorites/{favorite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_favorite(
    favorite_id: str, user: CurrentUser, service: ServiceDep
) -> None:
    service.delete_favorite(user, favorite_id)


@router.get("/search", response_model=SearchResponse)
def search(
    user: CurrentUser,
    service: ServiceDep,
    q: Annotated[str, Query(min_length=1, max_length=128)],
    limit: Annotated[int, Query(ge=1, le=50)] = 5,
) -> SearchResponse:
    items = service.search(q, limit)
    return SearchResponse(items=items, total=len(items))


@router.get("/workbench/todos")
def workbench_todos(user: CurrentUser, service: ServiceDep) -> list[dict]:
    return service.todos(user)
