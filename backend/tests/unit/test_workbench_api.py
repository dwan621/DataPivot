from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_asset_directory_and_asset_registry(client, admin_token):
    headers = _headers(admin_token)

    directory = client.post(
        "/api/v1/asset-directories",
        json={"name": "经营数据", "code": "operation"},
        headers=headers,
    )
    assert directory.status_code == 201, directory.text
    directory_id = directory.json()["id"]

    asset = client.post(
        "/api/v1/assets",
        json={
            "directory_id": directory_id,
            "name": "项目经营月报",
            "code": "project_ops_monthly",
            "asset_type": "table",
            "resource_id": "table-1",
            "description": "项目-月经营宽表",
        },
        headers=headers,
    )
    assert asset.status_code == 201, asset.text
    asset_id = asset.json()["id"]

    listed = client.get(
        "/api/v1/assets",
        params={"directory_id": directory_id, "keyword": "经营"},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == asset_id for item in listed.json()["items"])

    offline = client.post(f"/api/v1/assets/{asset_id}/offline", headers=headers)
    assert offline.status_code == 200, offline.text
    assert offline.json()["status"] == "offline"


def test_global_search_finds_table_and_asset(client, admin_token, db_session):
    from app.modules.catalog.models import DataSource, TableAsset

    headers = _headers(admin_token)
    datasource = DataSource(
        name="搜索源库",
        type="mysql",
        host="127.0.0.1",
        port=3306,
        database="demo",
        username="demo",
        password_enc="x",
    )
    table = TableAsset(
        datasource=datasource,
        database_name="demo",
        table_name="contract_fact",
        layer="dwd",
        description="合同事实表",
    )
    db_session.add_all([datasource, table])
    db_session.commit()

    directory = client.post(
        "/api/v1/asset-directories",
        json={"name": "合同资产目录", "code": "contracts"},
        headers=headers,
    ).json()
    client.post(
        "/api/v1/assets",
        json={
            "directory_id": directory["id"],
            "name": "合同事实资产",
            "code": "contract_asset",
            "asset_type": "table",
            "resource_id": str(table.id),
        },
        headers=headers,
    )

    response = client.get("/api/v1/search", params={"q": "合同"}, headers=headers)
    assert response.status_code == 200, response.text
    types = {item["type"] for item in response.json()["items"]}
    assert "table" in types
    assert "asset" in types


def test_favorites_roundtrip(client, admin_token):
    headers = _headers(admin_token)

    created = client.post(
        "/api/v1/favorites",
        json={
            "resource_type": "table",
            "resource_id": "table-42",
            "title": "项目合同明细",
            "route": "/design/tables/table-42",
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    favorite_id = created.json()["id"]

    listed = client.get("/api/v1/favorites", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == favorite_id for item in listed.json())

    deleted = client.delete(f"/api/v1/favorites/{favorite_id}", headers=headers)
    assert deleted.status_code == 204, deleted.text

    listed = client.get("/api/v1/favorites", headers=headers)
    assert all(item["id"] != favorite_id for item in listed.json())


def test_workbench_todos_aggregation(client, admin_token):
    headers = _headers(admin_token)
    response = client.get("/api/v1/workbench/todos", headers=headers)
    assert response.status_code == 200, response.text
    keys = {item["key"] for item in response.json()}
    assert {
        "approvals",
        "quality_issues",
        "asset_requests",
        "service_subscriptions",
        "push_applications",
        "failed_runs",
    } <= keys
