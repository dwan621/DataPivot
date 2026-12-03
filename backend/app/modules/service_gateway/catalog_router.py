from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.models import User
from app.modules.service_gateway.catalog import ServiceCatalog
from app.modules.service_gateway.schemas import (
    ApiCallLogRead,
    ApplicationCreate,
    ApplicationCreated,
    ApplicationRead,
    DataApiRead,
    PushApplicationCreate,
    PushApplicationRead,
    PushDeliveryRead,
    PushTaskCreate,
    PushTaskRead,
    ServiceDirectoryCreate,
    ServiceDirectoryRead,
    SubscriptionCreate,
    SubscriptionRead,
)
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["data-services"])

ReadUser = Annotated[User, Depends(require_permission("ops:read"))]
WriteUser = Annotated[User, Depends(require_permission("service:write"))]


def get_service(db: DbDep) -> ServiceCatalog:
    return ServiceCatalog(db)


ServiceDep = Annotated[ServiceCatalog, Depends(get_service)]


@router.get("/service-directories", response_model=list[ServiceDirectoryRead])
def list_directories(_: ReadUser, service: ServiceDep) -> list[ServiceDirectoryRead]:
    return [ServiceDirectoryRead.model_validate(item) for item in service.list_directories()]


@router.post(
    "/service-directories",
    response_model=ServiceDirectoryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_directory(
    payload: ServiceDirectoryCreate, _: WriteUser, service: ServiceDep
) -> ServiceDirectoryRead:
    return ServiceDirectoryRead.model_validate(service.create_directory(payload))


@router.delete("/service-directories/{directory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_directory(directory_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_directory(directory_id)


@router.get("/service-applications", response_model=list[ApplicationRead])
def list_applications(_: ReadUser, service: ServiceDep) -> list[ApplicationRead]:
    return [ApplicationRead.model_validate(item) for item in service.list_applications()]


@router.post(
    "/service-applications",
    response_model=ApplicationCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_application(
    payload: ApplicationCreate, _: WriteUser, service: ServiceDep
) -> ApplicationCreated:
    application, secret = service.create_application(payload)
    data = ApplicationCreated.model_validate(application)
    data.app_secret = secret
    return data


@router.delete("/service-applications/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_application(application_id)


@router.post("/data-apis/{code}/submit-review", response_model=DataApiRead)
def submit_review(code: str, _: WriteUser, service: ServiceDep) -> DataApiRead:
    return DataApiRead.model_validate(service.submit_review(code))


@router.post("/data-apis/{code}/approve", response_model=DataApiRead)
def approve_api(code: str, _: WriteUser, service: ServiceDep) -> DataApiRead:
    return DataApiRead.model_validate(service.review(code, True))


@router.post("/data-apis/{code}/reject", response_model=DataApiRead)
def reject_api(code: str, _: WriteUser, service: ServiceDep) -> DataApiRead:
    return DataApiRead.model_validate(service.review(code, False))


@router.post("/data-apis/{code}/publish", response_model=DataApiRead)
def publish_api(code: str, _: WriteUser, service: ServiceDep) -> DataApiRead:
    return DataApiRead.model_validate(service.publish(code))


@router.post("/data-apis/{code}/offline", response_model=DataApiRead)
def offline_api(code: str, _: WriteUser, service: ServiceDep) -> DataApiRead:
    return DataApiRead.model_validate(service.offline(code))


@router.get("/data-service-market", response_model=list[DataApiRead])
def service_market(_: ReadUser, service: ServiceDep) -> list[DataApiRead]:
    return [DataApiRead.model_validate(item) for item in service.market()]


@router.get("/api-subscriptions", response_model=list[SubscriptionRead])
def list_subscriptions(user: ReadUser, service: ServiceDep) -> list[SubscriptionRead]:
    return [SubscriptionRead.model_validate(item) for item in service.list_subscriptions(user)]


@router.post(
    "/api-subscriptions",
    response_model=SubscriptionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_subscription(
    payload: SubscriptionCreate, _: WriteUser, service: ServiceDep
) -> SubscriptionRead:
    return SubscriptionRead.model_validate(service.create_subscription(payload))


@router.post("/api-subscriptions/{subscription_id}/approve", response_model=SubscriptionRead)
def approve_subscription(
    subscription_id: str, _: WriteUser, service: ServiceDep
) -> SubscriptionRead:
    return SubscriptionRead.model_validate(service.act_subscription(subscription_id, True))


@router.post("/api-subscriptions/{subscription_id}/reject", response_model=SubscriptionRead)
def reject_subscription(
    subscription_id: str, _: WriteUser, service: ServiceDep
) -> SubscriptionRead:
    return SubscriptionRead.model_validate(service.act_subscription(subscription_id, False))


@router.get("/push-applications", response_model=list[PushApplicationRead])
def list_push_applications(_: ReadUser, service: ServiceDep) -> list[PushApplicationRead]:
    return [PushApplicationRead.model_validate(item) for item in service.list_push_applications()]


@router.post(
    "/push-applications",
    response_model=PushApplicationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_push_application(
    payload: PushApplicationCreate,
    user: ReadUser,
    service: ServiceDep,
) -> PushApplicationRead:
    return PushApplicationRead.model_validate(service.create_push_application(user, payload))


@router.post("/push-applications/{application_id}/approve", response_model=PushApplicationRead)
def approve_push_application(
    application_id: str, _: WriteUser, service: ServiceDep
) -> PushApplicationRead:
    return PushApplicationRead.model_validate(service.act_push_application(application_id, True))


@router.post("/push-applications/{application_id}/reject", response_model=PushApplicationRead)
def reject_push_application(
    application_id: str, _: WriteUser, service: ServiceDep
) -> PushApplicationRead:
    return PushApplicationRead.model_validate(service.act_push_application(application_id, False))


@router.get("/push-tasks", response_model=list[PushTaskRead])
def list_push_tasks(_: ReadUser, service: ServiceDep) -> list[PushTaskRead]:
    return [PushTaskRead.model_validate(item) for item in service.list_push_tasks()]


@router.post("/push-tasks", response_model=PushTaskRead, status_code=status.HTTP_201_CREATED)
def create_push_task(
    payload: PushTaskCreate,
    application_id: str,
    _: WriteUser,
    service: ServiceDep,
) -> PushTaskRead:
    return PushTaskRead.model_validate(service.create_push_task(payload, application_id))


@router.post("/push-tasks/{task_id}/execute", response_model=PushDeliveryRead)
def execute_push_task(task_id: str, _: WriteUser, service: ServiceDep) -> PushDeliveryRead:
    return PushDeliveryRead.model_validate(service.execute_push_task(task_id))


@router.get("/push-tasks/{task_id}/deliveries", response_model=list[PushDeliveryRead])
def list_deliveries(task_id: str, _: ReadUser, service: ServiceDep) -> list[PushDeliveryRead]:
    return [PushDeliveryRead.model_validate(item) for item in service.list_deliveries(task_id)]


@router.get("/service-call-logs", response_model=list[ApiCallLogRead])
def list_service_call_logs(_: ReadUser, service: ServiceDep) -> list[ApiCallLogRead]:
    return [ApiCallLogRead.model_validate(item) for item in service.list_call_logs()]
