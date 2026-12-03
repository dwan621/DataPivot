from __future__ import annotations

import hashlib
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import User
from app.modules.service_gateway.models import (
    ApiCallLog,
    ApiSubscription,
    Application,
    DataApi,
    PushApplication,
    PushDelivery,
    PushTask,
    ServiceDirectory,
)
from app.modules.service_gateway.schemas import (
    ApplicationCreate,
    PushApplicationCreate,
    PushTaskCreate,
    ServiceDirectoryCreate,
    SubscriptionCreate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ServiceCatalog:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_directories(self) -> list[ServiceDirectory]:
        return list(self.db.scalars(select(ServiceDirectory).order_by(ServiceDirectory.name)))

    def create_directory(self, payload: ServiceDirectoryCreate) -> ServiceDirectory:
        if self.db.scalar(select(ServiceDirectory).where(ServiceDirectory.code == payload.code)):
            raise ApiError("conflict", "接口目录编码已存在", status_code=409)
        directory = ServiceDirectory(**payload.model_dump())
        self.db.add(directory)
        self.db.commit()
        self.db.refresh(directory)
        return directory

    def delete_directory(self, directory_id: str) -> None:
        directory = self.db.get(ServiceDirectory, _uuid(directory_id, "接口目录"))
        if directory is None:
            raise ApiError("not_found", "接口目录不存在", status_code=404)
        self.db.delete(directory)
        self.db.commit()

    def list_applications(self) -> list[Application]:
        return list(self.db.scalars(select(Application).order_by(Application.name)))

    def create_application(self, payload: ApplicationCreate) -> tuple[Application, str]:
        if self.db.scalar(select(Application).where(Application.code == payload.code)):
            raise ApiError("conflict", "应用编码已存在", status_code=409)
        app_key = f"app_{secrets.token_hex(8)}"
        secret = secrets.token_urlsafe(24)
        application = Application(
            name=payload.name,
            code=payload.code,
            app_key=app_key,
            app_secret_hash=_hash(secret),
            owner=payload.owner,
            status="active",
        )
        self.db.add(application)
        self.db.commit()
        self.db.refresh(application)
        return application, secret

    def delete_application(self, application_id: str) -> None:
        application = self.db.get(Application, _uuid(application_id, "应用"))
        if application is None:
            raise ApiError("not_found", "应用不存在", status_code=404)
        self.db.delete(application)
        self.db.commit()

    def get_api(self, code: str) -> DataApi:
        api = self.db.scalar(select(DataApi).where(DataApi.code == code))
        if api is None:
            raise ApiError("not_found", "数据 API 不存在", status_code=404)
        return api

    def submit_review(self, code: str) -> DataApi:
        api = self.get_api(code)
        api.review_status = "pending"
        self.db.commit()
        self.db.refresh(api)
        return api

    def review(self, code: str, approve: bool) -> DataApi:
        api = self.get_api(code)
        if api.review_status != "pending":
            raise ApiError("invalid_status", "接口不在待审核状态", status_code=409)
        api.review_status = "approved" if approve else "rejected"
        self.db.commit()
        self.db.refresh(api)
        return api

    def publish(self, code: str) -> DataApi:
        api = self.get_api(code)
        if api.review_status != "approved":
            raise ApiError("not_approved", "接口未通过审核", status_code=409)
        api.publish_status = "published"
        self.db.commit()
        self.db.refresh(api)
        return api

    def offline(self, code: str) -> DataApi:
        api = self.get_api(code)
        api.publish_status = "offline"
        self.db.commit()
        self.db.refresh(api)
        return api

    def market(self) -> list[DataApi]:
        return list(self.db.scalars(select(DataApi).where(DataApi.publish_status == "published")))

    def list_subscriptions(self, user: User) -> list[ApiSubscription]:
        stmt = select(ApiSubscription).order_by(ApiSubscription.created_at.desc())
        if "admin" not in {role.code for role in user.roles}:
            apps = list(
                self.db.scalars(select(Application.id).where(Application.owner == user.username))
            )
            stmt = (
                stmt.where(ApiSubscription.application_id.in_(apps))
                if apps
                else stmt.where(ApiSubscription.id.is_(None))
            )
        return list(self.db.scalars(stmt))

    def create_subscription(self, payload: SubscriptionCreate) -> ApiSubscription:
        api = self.get_api(payload.api_code)
        application = self.db.get(Application, payload.application_id)
        if application is None:
            raise ApiError("not_found", "应用不存在", status_code=404)
        if payload.valid_to <= payload.valid_from:
            raise ApiError("invalid_validity", "有效期结束必须晚于开始", status_code=400)
        subscription = ApiSubscription(
            api_id=api.id,
            application_id=application.id,
            status="pending",
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            reason=payload.reason,
        )
        self.db.add(subscription)
        self.db.commit()
        self.db.refresh(subscription)
        return subscription

    def act_subscription(self, subscription_id: str, approve: bool) -> ApiSubscription:
        subscription = self.db.get(ApiSubscription, _uuid(subscription_id, "订阅"))
        if subscription is None:
            raise ApiError("not_found", "订阅不存在", status_code=404)
        if subscription.status != "pending":
            raise ApiError("invalid_status", "订阅已处理", status_code=409)
        subscription.status = "active" if approve else "rejected"
        self.db.commit()
        self.db.refresh(subscription)
        return subscription

    def list_push_applications(self) -> list[PushApplication]:
        return list(
            self.db.scalars(select(PushApplication).order_by(PushApplication.created_at.desc()))
        )

    def create_push_application(
        self, user: User, payload: PushApplicationCreate
    ) -> PushApplication:
        application = PushApplication(
            applicant_id=user.id,
            source_datasource_id=payload.source_datasource_id,
            source_table=payload.source_table,
            target_application_id=payload.target_application_id,
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            reason=payload.reason,
            status="pending",
        )
        self.db.add(application)
        self.db.commit()
        self.db.refresh(application)
        return application

    def act_push_application(self, application_id: str, approve: bool) -> PushApplication:
        application = self.db.get(PushApplication, _uuid(application_id, "推送申请"))
        if application is None:
            raise ApiError("not_found", "推送申请不存在", status_code=404)
        application.status = "approved" if approve else "rejected"
        self.db.commit()
        self.db.refresh(application)
        return application

    def create_push_task(self, payload: PushTaskCreate, application_id: str) -> PushTask:
        task = PushTask(
            name=payload.name,
            schedule_cron=payload.schedule_cron,
            status="enabled",
            push_application_id=_uuid(application_id, "推送申请"),
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def list_push_tasks(self) -> list[PushTask]:
        return list(self.db.scalars(select(PushTask).order_by(PushTask.name)))

    def execute_push_task(self, task_id: str) -> PushDelivery:
        task = self.db.get(PushTask, _uuid(task_id, "推送任务"))
        if task is None:
            raise ApiError("not_found", "推送任务不存在", status_code=404)
        delivery = PushDelivery(
            push_task_id=task.id,
            status="succeeded",
            rows=100,
            target_system="模拟目标系统",
            payload_preview='{"rows":100}',
        )
        self.db.add(delivery)
        self.db.commit()
        self.db.refresh(delivery)
        return delivery

    def list_deliveries(self, task_id: str) -> list[PushDelivery]:
        return list(
            self.db.scalars(
                select(PushDelivery)
                .where(PushDelivery.push_task_id == _uuid(task_id, "推送任务"))
                .order_by(PushDelivery.created_at.desc())
            )
        )

    def list_call_logs(self) -> list[ApiCallLog]:
        return list(
            self.db.scalars(select(ApiCallLog).order_by(ApiCallLog.created_at.desc()).limit(200))
        )
