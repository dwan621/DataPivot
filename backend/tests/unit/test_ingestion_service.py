import uuid

from app.integrations.mysql_source import SourceColumnSpec
from app.modules.catalog.models import DataSource
from app.modules.ingestion.models import IngestionWatermark
from app.modules.ingestion.schemas import IngestionTaskCreate
from app.modules.ingestion.service import IngestionService


class FakeSource:
    def __init__(self, rows):
        self.rows = rows

    def get_columns(self, table):
        return [
            SourceColumnSpec("project_id", "VARCHAR(32)", False, True),
            SourceColumnSpec("project_name", "VARCHAR(256)", True, False),
            SourceColumnSpec("updated_at", "DATETIME", True, False),
        ]

    def extract(self, table, columns, watermark_column=None, watermark_value=None, limit=None):
        rows = self.rows
        if watermark_column and watermark_value is not None:
            rows = [row for row in rows if row["updated_at"] > watermark_value]
        yield rows


class FakeDoris:
    def __init__(self):
        self.exists = False
        self.created = []
        self.rows = []

    def table_exists(self, table):
        return self.exists

    def create_table(self, ddl):
        self.exists = True
        self.created.append(ddl)

    def stream_load(self, table, rows, columns):
        self.rows.extend(rows)
        return len(rows)


def _datasource(db):
    datasource = DataSource(
        name=f"src-{uuid.uuid4().hex[:8]}",
        host="127.0.0.1",
        port=3306,
        database="datapivot_source",
        username="reader",
        password_enc="x",
        options={},
        status="active",
    )
    db.add(datasource)
    db.commit()
    db.refresh(datasource)
    return datasource


def _task(service, datasource, name, mode="full", watermark_column=None):
    return service.create_task(
        IngestionTaskCreate(
            name=f"{name}-{uuid.uuid4().hex[:8]}",
            datasource_id=str(datasource.id),
            source_table="project",
            target_table="ods_project",
            mode=mode,
            watermark_column=watermark_column,
        )
    )


def test_full_ingestion_writes_ods(db_session):
    datasource = _datasource(db_session)
    rows = [
        {"project_id": "P1", "project_name": "A", "updated_at": "2026-11-30 09:00:00"},
        {"project_id": "P2", "project_name": "B", "updated_at": "2026-11-30 09:30:00"},
        {"project_id": "P3", "project_name": "C", "updated_at": "2026-11-30 10:00:00"},
    ]
    doris = FakeDoris()
    service = IngestionService(db_session, lambda ds: FakeSource(rows), doris)
    task = _task(service, datasource, "full")
    run = service.run_task(str(task.id), "test")
    assert run.status == "succeeded"
    assert run.rows_read == 3
    assert run.rows_written == 3
    assert doris.rows[0]["project_id"] == "P1"
    assert doris.rows[0]["dt"] == "2026-11-30"
    assert doris.created


def test_incremental_ingestion_advances_watermark(db_session):
    datasource = _datasource(db_session)
    rows = [
        {"project_id": "P1", "project_name": "A", "updated_at": "2026-11-30 09:00:00"},
        {"project_id": "P2", "project_name": "B", "updated_at": "2026-11-30 10:00:00"},
    ]
    doris = FakeDoris()
    service = IngestionService(db_session, lambda ds: FakeSource(rows), doris)
    task = _task(service, datasource, "inc", mode="incremental", watermark_column="updated_at")

    run1 = service.run_task(str(task.id), "test")
    assert run1.status == "succeeded"
    assert run1.rows_written == 2

    watermark = db_session.get(IngestionWatermark, task.id)
    assert watermark is not None
    assert watermark.value == "2026-11-30 10:00:00"

    run2 = service.run_task(str(task.id), "test")
    assert run2.status == "succeeded"
    assert run2.rows_written == 0
