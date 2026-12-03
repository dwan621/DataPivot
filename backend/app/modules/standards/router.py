from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import User
from app.modules.standards.schemas import (
    CategoryCreate,
    CategoryRead,
    CodeItemCreate,
    CodeItemRead,
    CodeTableCreate,
    CodeTableRead,
    ElementCreate,
    ElementRead,
    NormCreate,
    NormLinkCreate,
    NormLinkRead,
    NormRead,
    WordRootCreate,
    WordRootRead,
    WordSuggestion,
)
from app.modules.standards.service import StandardsService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["standards"])

ReadUser = Annotated[User, Depends(require_permission("catalog:read"))]
WriteUser = Annotated[User, Depends(require_permission("governance:write"))]


def get_service(db: DbDep) -> StandardsService:
    return StandardsService(db)


ServiceDep = Annotated[StandardsService, Depends(get_service)]


@router.get("/standard-norms", response_model=list[NormRead])
def list_norms(_: ReadUser, service: ServiceDep) -> list[NormRead]:
    return [NormRead.model_validate(item) for item in service.list_norms()]


@router.post("/standard-norms", response_model=NormRead, status_code=status.HTTP_201_CREATED)
def create_norm(payload: NormCreate, _: WriteUser, service: ServiceDep) -> NormRead:
    return NormRead.model_validate(service.create_norm(payload))


@router.put("/standard-norms/{norm_id}", response_model=NormRead)
def update_norm(norm_id: str, payload: NormCreate, _: WriteUser, service: ServiceDep) -> NormRead:
    return NormRead.model_validate(service.update_norm(norm_id, payload))


@router.delete("/standard-norms/{norm_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_norm(norm_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_norm(norm_id)


@router.get("/standard-norms/{norm_id}/links", response_model=list[NormLinkRead])
def list_norm_links(norm_id: str, _: ReadUser, service: ServiceDep) -> list[NormLinkRead]:
    return [NormLinkRead.model_validate(item) for item in service.list_norm_links(norm_id)]


@router.post(
    "/standard-norms/{norm_id}/links",
    response_model=NormLinkRead,
    status_code=status.HTTP_201_CREATED,
)
def create_norm_link(
    norm_id: str, payload: NormLinkCreate, _: WriteUser, service: ServiceDep
) -> NormLinkRead:
    return NormLinkRead.model_validate(service.create_norm_link(norm_id, payload))


@router.delete("/standard-norm-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_norm_link(link_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_norm_link(link_id)


@router.get("/data-element-categories", response_model=list[CategoryRead])
def list_element_categories(_: ReadUser, service: ServiceDep) -> list[CategoryRead]:
    return [CategoryRead.model_validate(item) for item in service.list_element_categories()]


@router.get("/data-element-categories/tree", response_model=list[CategoryRead])
def element_category_tree(_: ReadUser, service: ServiceDep) -> list[CategoryRead]:
    return service.element_tree()


@router.post(
    "/data-element-categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED
)
def create_element_category(
    payload: CategoryCreate, _: WriteUser, service: ServiceDep
) -> CategoryRead:
    return CategoryRead.model_validate(service.create_element_category(payload))


@router.delete("/data-element-categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_element_category(category_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_element_category(category_id)


@router.get("/data-elements", response_model=list[ElementRead])
def list_elements(
    _: ReadUser,
    service: ServiceDep,
    element_type: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
) -> list[ElementRead]:
    return [
        ElementRead.model_validate(item)
        for item in service.list_elements(element_type, category_id)
    ]


@router.post("/data-elements", response_model=ElementRead, status_code=status.HTTP_201_CREATED)
def create_element(payload: ElementCreate, _: WriteUser, service: ServiceDep) -> ElementRead:
    return ElementRead.model_validate(service.create_element(payload))


@router.put("/data-elements/{element_id}", response_model=ElementRead)
def update_element(
    element_id: str, payload: ElementCreate, _: WriteUser, service: ServiceDep
) -> ElementRead:
    return ElementRead.model_validate(service.update_element(element_id, payload))


@router.delete("/data-elements/{element_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_element(element_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_element(element_id)


@router.get("/code-table-categories", response_model=list[CategoryRead])
def list_code_categories(_: ReadUser, service: ServiceDep) -> list[CategoryRead]:
    return [CategoryRead.model_validate(item) for item in service.list_code_categories()]


@router.get("/code-table-categories/tree", response_model=list[CategoryRead])
def code_category_tree(_: ReadUser, service: ServiceDep) -> list[CategoryRead]:
    return service.code_category_tree()


@router.post(
    "/code-table-categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED
)
def create_code_category(
    payload: CategoryCreate, _: WriteUser, service: ServiceDep
) -> CategoryRead:
    return CategoryRead.model_validate(service.create_code_category(payload))


@router.get("/code-tables", response_model=list[CodeTableRead])
def list_code_tables(
    _: ReadUser,
    service: ServiceDep,
    category_id: str | None = Query(default=None),
) -> list[CodeTableRead]:
    return [CodeTableRead.model_validate(item) for item in service.list_code_tables(category_id)]


@router.post("/code-tables", response_model=CodeTableRead, status_code=status.HTTP_201_CREATED)
def create_code_table(payload: CodeTableCreate, _: WriteUser, service: ServiceDep) -> CodeTableRead:
    return CodeTableRead.model_validate(service.create_code_table(payload))


@router.delete("/code-tables/{table_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_code_table(table_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_code_table(table_id)


@router.get("/code-tables/{table_id}/items", response_model=list[CodeItemRead])
def list_code_items(table_id: str, _: ReadUser, service: ServiceDep) -> list[CodeItemRead]:
    return [CodeItemRead.model_validate(item) for item in service.list_code_items(table_id)]


@router.post(
    "/code-tables/{table_id}/items",
    response_model=CodeItemRead,
    status_code=status.HTTP_201_CREATED,
)
def create_code_item(
    table_id: str, payload: CodeItemCreate, _: WriteUser, service: ServiceDep
) -> CodeItemRead:
    return CodeItemRead.model_validate(service.create_code_item(table_id, payload))


@router.delete("/code-table-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_code_item(item_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_code_item(item_id)


@router.get("/word-root-categories", response_model=list[CategoryRead])
def list_word_categories(_: ReadUser, service: ServiceDep) -> list[CategoryRead]:
    return [CategoryRead.model_validate(item) for item in service.list_word_categories()]


@router.get("/word-root-categories/tree", response_model=list[CategoryRead])
def word_category_tree(_: ReadUser, service: ServiceDep) -> list[CategoryRead]:
    return service.word_category_tree()


@router.post(
    "/word-root-categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED
)
def create_word_category(
    payload: CategoryCreate, _: WriteUser, service: ServiceDep
) -> CategoryRead:
    return CategoryRead.model_validate(service.create_word_category(payload))


@router.get("/word-roots", response_model=list[WordRootRead])
def list_word_roots(
    _: ReadUser,
    service: ServiceDep,
    category_id: str | None = Query(default=None),
) -> list[WordRootRead]:
    return [WordRootRead.model_validate(item) for item in service.list_word_roots(category_id)]


@router.get("/word-roots/suggest", response_model=list[WordSuggestion])
def suggest_word_roots(
    _: ReadUser,
    service: ServiceDep,
    q: str = Query(min_length=1),
) -> list[WordSuggestion]:
    return [
        WordSuggestion(
            english_abbr=item.english_abbr,
            english_full=item.english_full,
            chinese_names=item.chinese_names,
        )
        for item in service.suggest(q)
    ]


@router.post("/word-roots", response_model=WordRootRead, status_code=status.HTTP_201_CREATED)
def create_word_root(payload: WordRootCreate, _: WriteUser, service: ServiceDep) -> WordRootRead:
    return WordRootRead.model_validate(service.create_word_root(payload))


@router.delete("/word-roots/{root_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_word_root(root_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_word_root(root_id)
