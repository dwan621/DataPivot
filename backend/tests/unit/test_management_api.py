from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _postgres_datasource(client, token: str) -> dict:
    response = client.post(
        "/api/v1/datasources",
        json={
            "name": "测试 PostgreSQL 源",
            "type": "postgresql",
            "host": "127.0.0.1",
            "port": 55434,
            "database": "datapivot_test",
            "username": "datapivot",
            "password": "datapivot",
        },
        headers=_headers(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_postgres_datasource_connection_and_data_lake(client, admin_token):
    headers = _headers(admin_token)
    datasource = _postgres_datasource(client, admin_token)
    assert datasource["type"] == "postgresql"

    tested = client.post(
        f"/api/v1/datasources/{datasource['id']}/test", headers=headers
    )
    assert tested.status_code == 200, tested.text
    assert tested.json()["ok"] is True

    lake = client.post(
        "/api/v1/data-lakes",
        json={
            "name": "测试数据湖",
            "datasource_id": datasource["id"],
            "description": "Doris 物理仓库",
        },
        headers=headers,
    )
    assert lake.status_code == 201, lake.text
    lake_id = lake.json()["id"]

    listed = client.get("/api/v1/data-lakes", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == lake_id for item in listed.json())

    deleted = client.delete(f"/api/v1/data-lakes/{lake_id}", headers=headers)
    assert deleted.status_code == 204, deleted.text


def test_oracle_datasource_is_placeholder(client, admin_token):
    response = client.post(
        "/api/v1/datasources",
        json={
            "name": "Oracle 占位",
            "type": "oracle",
            "host": "127.0.0.1",
            "port": 1521,
            "database": "orcl",
            "username": "demo",
            "password": "demo",
        },
        headers=_headers(admin_token),
    )
    assert response.status_code == 201, response.text

    tested = client.post(
        f"/api/v1/datasources/{response.json()['id']}/test",
        headers=_headers(admin_token),
    )
    assert tested.status_code == 400, tested.text
    assert "演示未接入" in tested.json()["detail"]


def test_layer_inference_and_warehouse_layers():
    from app.modules.catalog.service import _layer_for
    from app.modules.warehouse.schemas import WarehouseModelCreate

    assert _layer_for("ods_org") == "ods"
    assert _layer_for("dws_project_monthly") == "dws"
    assert _layer_for("dwm_project_tag") == "dwm"
    assert _layer_for("app_project_ops_monthly") == "app"
    assert _layer_for("ads_legacy_table") == "app"

    model = WarehouseModelCreate(
        name="app_demo", layer="app", columns=[{"name": "id", "type": "INT"}]
    )
    assert model.layer == "app"
