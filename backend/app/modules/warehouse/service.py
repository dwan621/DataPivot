from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.scheduler.base import SchedulerAdapter
from app.modules.warehouse.models import (
    EtlTask,
    SchedulerRun,
    SchedulerWorkflow,
    WarehouseModel,
)
from app.modules.warehouse.schemas import EtlTaskCreate, WarehouseModelCreate


def build_model_ddl(model: WarehouseModel) -> str:
    columns = model.columns or []
    if not columns:
        raise ApiError("invalid_model", "模型至少需要一个字段", status_code=400)
    lines = []
    for column in columns:
        suffix = "" if column.get("nullable", True) else " NOT NULL"
        lines.append(f"  {column['name']} {column['type']}{suffix},")
    key_column = next(
        (column["name"] for column in columns if column["name"].endswith("_id")),
        columns[0]["name"],
    )
    partition = model.partition_column or "stat_month"
    body = "\n".join(lines)
    return (
        f"CREATE TABLE IF NOT EXISTS {model.name} (\n"
        f"{body}\n"
        f")\n"
        f"DUPLICATE KEY({key_column})\n"
        f"PARTITION BY RANGE({partition}) ()\n"
        f"DISTRIBUTED BY HASH({key_column}) BUCKETS {model.bucket_count}\n"
        f"PROPERTIES (\n"
        f'  "dynamic_partition.enable" = "true",\n'
        f'  "dynamic_partition.time_unit" = "MONTH",\n'
        f'  "dynamic_partition.start" = "-24",\n'
        f'  "dynamic_partition.end" = "3",\n'
        f'  "dynamic_partition.prefix" = "p",\n'
        f'  "dynamic_partition.create_history_partition" = "true",\n'
        f'  "replication_num" = "1"\n'
        f");"
    )


class WarehouseService:
    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def create_model(self, payload: WarehouseModelCreate) -> WarehouseModel:
        if self.db.scalar(select(WarehouseModel).where(WarehouseModel.name == payload.name)):
            raise ApiError("conflict", "模型名称已存在", status_code=409)
        model = WarehouseModel(
            name=payload.name,
            layer=payload.layer,
            description=payload.description,
            columns=payload.columns,
            partition_column=payload.partition_column,
            bucket_count=payload.bucket_count,
            owner=payload.owner,
            status="draft",
        )
        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)
        return model

    def get_model(self, model_id: str) -> WarehouseModel:
        try:
            key = uuid.UUID(model_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的模型 ID", status_code=400) from exc
        model = self.db.get(WarehouseModel, key)
        if model is None:
            raise ApiError("not_found", "模型不存在", status_code=404)
        return model

    def list_models(self, limit: int, offset: int) -> tuple[list[WarehouseModel], int]:
        total = int(self.db.scalar(select(func.count()).select_from(WarehouseModel)) or 0)
        items = list(
            self.db.scalars(
                select(WarehouseModel)
                .order_by(WarehouseModel.name)
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def preview_ddl(self, model_id: str) -> str:
        return build_model_ddl(self.get_model(model_id))

    def create_table(self, model_id: str) -> str:
        ddl = self.preview_ddl(model_id)
        self.doris.create_table(ddl)
        return ddl


class EtlService:
    def __init__(
        self,
        db: Session,
        doris: DorisClient,
        scheduler: SchedulerAdapter,
    ) -> None:
        self.db = db
        self.doris = doris
        self.scheduler = scheduler

    def create_task(self, payload: EtlTaskCreate) -> EtlTask:
        if self.db.scalar(select(EtlTask).where(EtlTask.name == payload.name)):
            raise ApiError("conflict", "ETL 任务名称已存在", status_code=409)
        task = EtlTask(
            name=payload.name,
            target_table=payload.target_table,
            sql=payload.sql,
            dependencies=payload.dependencies,
            schedule_cron=payload.schedule_cron,
            status="draft",
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def get_task(self, task_id: str) -> EtlTask:
        try:
            key = uuid.UUID(task_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的 ETL 任务 ID", status_code=400) from exc
        task = self.db.get(EtlTask, key)
        if task is None:
            raise ApiError("not_found", "ETL 任务不存在", status_code=404)
        return task

    def list_tasks(self, limit: int, offset: int) -> tuple[list[EtlTask], int]:
        total = int(self.db.scalar(select(func.count()).select_from(EtlTask)) or 0)
        items = list(
            self.db.scalars(
                select(EtlTask).order_by(EtlTask.name).offset(offset).limit(limit)
            )
        )
        return items, total

    def publish(self, task_id: str) -> SchedulerWorkflow:
        task = self.get_task(task_id)
        if task.scheduler_workflow_id:
            workflow = self.db.get(SchedulerWorkflow, task.scheduler_workflow_id)
            if workflow is not None:
                return workflow
        workflow = SchedulerWorkflow(
            name=task.name,
            type="etl",
            adapter=self.scheduler.name,
            definition={"sql": task.sql, "task_id": str(task.id)},
            cron=task.schedule_cron,
            status="active",
            published_at=datetime.now(UTC),
        )
        self.db.add(workflow)
        self.db.flush()
        workflow.external_id = self.scheduler.publish(workflow)
        task.scheduler_workflow_id = workflow.id
        task.status = "published"
        self.db.commit()
        self.db.refresh(workflow)
        return workflow

    def run(self, task_id: str) -> SchedulerRun:
        task = self.get_task(task_id)
        if task.scheduler_workflow_id is None:
            raise ApiError("not_published", "请先发布 ETL 任务", status_code=400)
        return self.scheduler.trigger(
            str(task.scheduler_workflow_id), {"task_id": str(task.id)}
        )

    def list_runs(self, limit: int, offset: int) -> tuple[list[SchedulerRun], int]:
        total = int(self.db.scalar(select(func.count()).select_from(SchedulerRun)) or 0)
        items = list(
            self.db.scalars(
                select(SchedulerRun)
                .order_by(SchedulerRun.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total
