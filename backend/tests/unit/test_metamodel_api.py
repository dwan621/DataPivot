from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_metamodel_package_model_and_relations(client, admin_token):
    headers = _headers(admin_token)
    root = client.post(
        "/api/v1/metamodel-packages",
        json={"name": "核心元模型", "code": "core"},
        headers=headers,
    )
    assert root.status_code == 201, root.text
    root_id = root.json()["id"]
    child = client.post(
        "/api/v1/metamodel-packages",
        json={"name": "关系型模型", "code": "relational", "parent_id": root_id},
        headers=headers,
    )
    assert child.status_code == 201, child.text

    tree = client.get("/api/v1/metamodel-packages/tree", headers=headers)
    assert tree.status_code == 200, tree.text
    assert tree.json()[0]["children"][0]["code"] == "relational"

    first = client.post(
        "/api/v1/metamodels",
        json={"package_id": root_id, "code": "entity", "name": "实体"},
        headers=headers,
    )
    assert first.status_code == 201, first.text
    second = client.post(
        "/api/v1/metamodels",
        json={"package_id": root_id, "code": "table", "name": "表"},
        headers=headers,
    )
    assert second.status_code == 201, second.text

    relation = client.post(
        f"/api/v1/metamodels/{first.json()['id']}/relations",
        json={
            "relation_type": "inheritance",
            "target_metamodel_id": second.json()["id"],
        },
        headers=headers,
    )
    assert relation.status_code == 201, relation.text

    relations = client.get(
        f"/api/v1/metamodels/{first.json()['id']}/relations", headers=headers
    )
    assert relations.status_code == 200, relations.text
    assert len(relations.json()) == 1

    blocked = client.delete(
        f"/api/v1/metamodel-packages/{root_id}", headers=headers
    )
    assert blocked.status_code == 409, blocked.text


def test_metadata_maintenance_updates_table(client, admin_token, db_session):
    from app.modules.catalog.models import DataSource, TableAsset

    datasource = DataSource(
        name="元数据源",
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
    )
    db_session.add_all([datasource, table])
    db_session.commit()

    response = client.put(
        f"/api/v1/catalog/tables/{table.id}",
        json={"description": "合同事实表", "owner": "数据工程组", "tags": ["合同"]},
        headers=_headers(admin_token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["description"] == "合同事实表"
    assert response.json()["owner"] == "数据工程组"
    assert response.json()["tags"] == ["合同"]
