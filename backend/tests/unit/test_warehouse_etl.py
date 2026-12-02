import uuid

import pytest

from app.errors import ApiError
from app.integrations.scheduler.local import LocalSchedulerAdapter
from app.modules.warehouse.models import WarehouseModel
from app.modules.warehouse.schemas import (
    EtlTaskCreate,
    WarehouseModelCreate,
    WarehouseModelUpdate,
)
from app.modules.warehouse.service import (
    EtlService,
    WarehouseService,
    build_model_ddl,
)


class FakeDoris:
    def __init__(self):
        self.executed = []
        self.created = []
        self.rows = []

    def execute(self, sql, params=None):
        self.executed.append(sql)
        return self.rows

    def create_table(self, ddl):
        self.created.append(ddl)


def test_build_model_ddl():
    model = WarehouseModel(
        name="dws_project_monthly",
        layer="dws",
        columns=[
            {"name": "project_id", "type": "VARCHAR(32)"},
            {"name": "stat_month", "type": "DATE"},
        ],
        partition_column="stat_month",
        bucket_count=4,
    )
    ddl = build_model_ddl(model)
    assert "DUPLICATE KEY(project_id)" in ddl
    assert "PARTITION BY RANGE(stat_month)" in ddl
    assert "BUCKETS 4" in ddl


def test_etl_publish_and_run(db_session):
    doris = FakeDoris()
    service = EtlService(db_session, doris, LocalSchedulerAdapter(db_session, doris))
    task = service.create_task(
        EtlTaskCreate(
            name=f"etl-{uuid.uuid4().hex[:8]}",
            target_table="dws_project_monthly",
            sql="INSERT INTO dws_project_monthly SELECT * FROM dwd_project",
        )
    )

    workflow = service.publish(str(task.id))
    assert workflow.external_id

    run = service.run(str(task.id))
    assert run.status == "succeeded"
    assert doris.executed
    assert "INSERT INTO" in doris.executed[0].upper()


def _model_payload(name: str) -> WarehouseModelCreate:
    return WarehouseModelCreate(
        name=name,
        layer="dws",
        columns=[{"name": "project_id", "type": "VARCHAR(32)"}],
        partition_column="stat_month",
        bucket_count=4,
        owner="engineer",
    )


def test_update_model_and_preview(db_session):
    doris = FakeDoris()
    service = WarehouseService(db_session, doris)
    name = f"dws_preview_{uuid.uuid4().hex[:8]}"
    model = service.create_model(_model_payload(name))

    updated = service.update_model(
        str(model.id), WarehouseModelUpdate(description="updated", bucket_count=8)
    )
    assert updated.description == "updated"
    assert updated.bucket_count == 8

    doris.rows = [{"project_id": "P1"}]
    result = service.preview_sql(f"SELECT project_id FROM {name}", 10)
    assert result.columns == ["project_id"]
    assert result.rows == [["P1"]]
    assert "LIMIT 200" in result.sql.upper()

    table = service.preview_table(name, 5)
    assert table.columns == ["project_id"]
    assert "LIMIT 5" in table.sql

    with pytest.raises(ApiError) as exc:
        service.preview_table("missing_table", 5)
    assert exc.value.status_code == 404


def test_update_model_duplicate_name(db_session):
    doris = FakeDoris()
    service = WarehouseService(db_session, doris)
    first_name = f"dws_first_{uuid.uuid4().hex[:8]}"
    second_name = f"dws_second_{uuid.uuid4().hex[:8]}"
    service.create_model(_model_payload(first_name))
    second = service.create_model(_model_payload(second_name))

    with pytest.raises(ApiError) as exc:
        service.update_model(str(second.id), WarehouseModelUpdate(name=first_name))
    assert exc.value.status_code == 409


def test_workflow_list_and_trigger(db_session):
    doris = FakeDoris()
    service = EtlService(db_session, doris, LocalSchedulerAdapter(db_session, doris))
    task = service.create_task(
        EtlTaskCreate(
            name=f"etl-{uuid.uuid4().hex[:8]}",
            target_table="dws_project_monthly",
            sql="INSERT INTO dws_project_monthly SELECT * FROM dwd_project",
        )
    )
    workflow = service.publish(str(task.id))

    workflows, total = service.list_workflows(limit=50, offset=0)
    assert total >= 1
    assert any(item.id == workflow.id for item in workflows)

    run = service.trigger_workflow(str(workflow.id), {"triggered_by": "manual"})
    assert run.status == "succeeded"

    runs, run_total = service.list_runs(limit=50, offset=0, workflow_id=str(workflow.id))
    assert run_total == 1
    assert runs[0].id == run.id

    with pytest.raises(ApiError) as exc:
        service.trigger_workflow("not-a-uuid", {})
    assert exc.value.status_code == 400
