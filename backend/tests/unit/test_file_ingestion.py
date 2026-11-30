from app.integrations.object_store import LocalObjectStore
from app.modules.ingestion.file_service import FileService, infer_file_schema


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


def test_infer_utf8_bom_csv():
    schema = infer_file_schema(
        b"\xef\xbb\xbfproject_code,name\nP1,Alpha\n", "a.csv"
    )
    assert schema.columns[0].name == "project_code"
    assert schema.encoding in {"utf-8-sig", "utf-8"}


def test_infer_gbk_csv():
    schema = infer_file_schema("项目编码,名称\nP1,测试\n".encode("gbk"), "a.csv")
    assert schema.encoding == "gbk"
    assert schema.columns[0].name == "项目编码"


def test_upload_preview_and_import_csv(db_session, tmp_path):
    store = LocalObjectStore(tmp_path)
    doris = FakeDoris()
    service = FileService(db_session, store, doris)
    data = b"project_code,name,budget\nP1,Alpha,100.5\nP2,Beta,200.0\n"

    asset = service.upload("projects.csv", data, "text/csv", "tester")
    assert asset.size_bytes == len(data)

    preview = service.preview(str(asset.id))
    assert len(preview) == 2
    assert preview[0]["project_code"] == "P1"

    result = service.import_to_ods(str(asset.id), {}, "ods_project_ledger")
    assert result.rows_written == 2
    assert doris.rows[0]["project_code"] == "P1"
    assert "dt" in doris.rows[0]
    assert doris.created
