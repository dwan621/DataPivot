from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class FakeDoris:
    def execute(self, sql: str, params=None) -> list[dict]:
        return [{"project_id": "p1", "amount": 10}]


def test_resource_library_and_exploration(client, admin_token, app):
    headers = _headers(admin_token)
    folder = client.post(
        "/api/v1/development/resource-folders",
        json={"name": "脚本目录", "folder_type": "script"},
        headers=headers,
    )
    assert folder.status_code == 201, folder.text
    file = client.post(
        "/api/v1/development/resource-files",
        json={
            "name": "etl.sql",
            "folder_id": folder.json()["id"],
            "content": "SELECT 1",
        },
        headers=headers,
    )
    assert file.status_code == 201, file.text
    udf = client.post(
        "/api/v1/development/udfs",
        json={"name": "my_udf", "class_name": "com.demo.MyUdf"},
        headers=headers,
    )
    assert udf.status_code == 201, udf.text

    from app.modules.development.router import get_doris_client

    app.dependency_overrides[get_doris_client] = lambda: FakeDoris()
    result = client.post(
        "/api/v1/development/explore", json={"sql": "SELECT 1"}, headers=headers
    )
    assert result.status_code == 200, result.text
    assert result.json()["columns"] == ["project_id", "amount"]
    history = client.get("/api/v1/development/explorations", headers=headers)
    assert history.status_code == 200, history.text
    assert len(history.json()) == 1


def test_realtime_view_creation(client, admin_token, db_session):
    from app.modules.catalog.models import DataSource

    db_session.add(
        DataSource(
            name="实时视图源",
            type="mysql",
            host="127.0.0.1",
            port=3306,
            database="datapivot",
            username="demo",
            password_enc="x",
        )
    )
    db_session.commit()
    headers = _headers(admin_token)
    created = client.post(
        "/api/v1/development/realtime-tasks",
        json={"name": "实时视图", "code": "rt_view", "table_name": "app_rt_view"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "view"
    listed = client.get("/api/v1/development/realtime-tasks", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(item["code"] == "rt_view" for item in listed.json())
