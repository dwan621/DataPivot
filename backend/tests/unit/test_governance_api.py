import uuid


def test_quality_rule_crud(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    name = f"rule-{uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/v1/quality/rules",
        headers=headers,
        json={
            "name": name,
            "table_name": "dwd_project",
            "column_name": "project_id",
            "rule_type": "not_null",
            "config": {},
            "owner": "engineer",
        },
    )
    assert created.status_code == 201, created.text
    rule = created.json()
    assert rule["enabled"] is True

    updated = client.put(
        f"/api/v1/quality/rules/{rule['id']}",
        headers=headers,
        json={"enabled": False, "threshold": 5},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["enabled"] is False

    invalid = client.post(
        "/api/v1/quality/rules",
        headers=headers,
        json={
            "name": f"rule-{uuid.uuid4().hex[:8]}",
            "table_name": "dwd_project",
            "rule_type": "range",
            "config": {},
        },
    )
    assert invalid.status_code == 400

    deleted = client.delete(f"/api/v1/quality/rules/{rule['id']}", headers=headers)
    assert deleted.status_code == 204
    listing = client.get("/api/v1/quality/rules", headers=headers)
    assert listing.status_code == 200
    assert all(item["id"] != rule["id"] for item in listing.json())


def test_standard_dict_crud(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    code = f"DICT_{uuid.uuid4().hex[:8].upper()}"
    created = client.post(
        "/api/v1/standards/dicts",
        headers=headers,
        json={"code": code, "name": "项目状态", "description": "合同项目状态"},
    )
    assert created.status_code == 201, created.text
    item = created.json()

    updated = client.put(
        f"/api/v1/standards/dicts/{item['id']}",
        headers=headers,
        json={"name": "项目状态字典", "description": "已更新"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "项目状态字典"

    deleted = client.delete(f"/api/v1/standards/dicts/{item['id']}", headers=headers)
    assert deleted.status_code == 204
    listing = client.get("/api/v1/standards/dicts", headers=headers)
    assert listing.status_code == 200
    assert all(entry["id"] != item["id"] for entry in listing.json())
