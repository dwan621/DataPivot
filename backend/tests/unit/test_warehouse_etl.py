import uuid

from app.integrations.scheduler.local import LocalSchedulerAdapter
from app.modules.warehouse.models import WarehouseModel
from app.modules.warehouse.schemas import EtlTaskCreate
from app.modules.warehouse.service import EtlService, build_model_ddl


class FakeDoris:
    def __init__(self):
        self.executed = []
        self.created = []

    def execute(self, sql, params=None):
        self.executed.append(sql)
        return []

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
