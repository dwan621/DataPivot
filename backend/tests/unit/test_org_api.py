from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_department_tree_crud(client, admin_token):
    headers = _headers(admin_token)

    parent = client.post(
        "/api/v1/departments",
        json={"name": "华东大区", "code": "east-region", "sort_order": 1},
        headers=headers,
    )
    assert parent.status_code == 201, parent.text
    parent_id = parent.json()["id"]

    child = client.post(
        "/api/v1/departments",
        json={"name": "上海分公司", "code": "shanghai-test", "parent_id": parent_id},
        headers=headers,
    )
    assert child.status_code == 201, child.text
    child_id = child.json()["id"]

    tree = client.get("/api/v1/departments/tree", headers=headers)
    assert tree.status_code == 200, tree.text
    roots = tree.json()
    east = next(item for item in roots if item["id"] == parent_id)
    assert [item["id"] for item in east["children"]] == [child_id]

    renamed = client.put(
        f"/api/v1/departments/{child_id}",
        json={"name": "上海一部"},
        headers=headers,
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "上海一部"

    conflict = client.delete(f"/api/v1/departments/{parent_id}", headers=headers)
    assert conflict.status_code == 409, conflict.text

    moved = client.post(
        f"/api/v1/departments/{child_id}/move",
        json={"parent_id": None},
        headers=headers,
    )
    assert moved.status_code == 200, moved.text

    roots = client.get("/api/v1/departments/tree", headers=headers).json()
    assert {item["id"] for item in roots} >= {parent_id, child_id}


def test_function_resources_and_role_grants(client, admin_token):
    headers = _headers(admin_token)

    menu = client.post(
        "/api/v1/function-resources",
        json={
            "code": "workbench",
            "name": "工作台",
            "type": "menu",
            "route": "/workbench",
            "sort_order": 1,
        },
        headers=headers,
    )
    assert menu.status_code == 201, menu.text
    menu_id = menu.json()["id"]

    button = client.post(
        "/api/v1/function-resources",
        json={
            "code": "approval:approve",
            "name": "审批",
            "type": "button",
            "parent_id": menu_id,
        },
        headers=headers,
    )
    assert button.status_code == 201, button.text

    tree = client.get("/api/v1/function-resources/tree", headers=headers)
    assert tree.status_code == 200, tree.text
    assert any(item["code"] == "workbench" for item in tree.json())

    roles = client.get("/api/v1/roles", headers=headers)
    assert roles.status_code == 200, roles.text
    admin_role = next(item for item in roles.json()["items"] if item["code"] == "admin")

    grant = client.put(
        f"/api/v1/roles/{admin_role['id']}/function-resources",
        json={"resource_ids": [menu_id, button.json()["id"]]},
        headers=headers,
    )
    assert grant.status_code == 200, grant.text

    granted = client.get(
        f"/api/v1/roles/{admin_role['id']}/function-resources", headers=headers
    )
    assert granted.status_code == 200, granted.text
    assert {item["code"] for item in granted.json()} >= {
        "workbench",
        "approval:approve",
    }


def test_user_can_belong_to_multiple_departments(client, admin_token):
    headers = _headers(admin_token)

    first = client.post(
        "/api/v1/departments",
        json={"name": "总部", "code": "hq-test"},
        headers=headers,
    ).json()
    second = client.post(
        "/api/v1/departments",
        json={"name": "华东大区", "code": "east-test"},
        headers=headers,
    ).json()

    created = client.post(
        "/api/v1/users",
        json={
            "username": "multi_dept",
            "password": "123456",
            "display_name": "多部门用户",
            "roles": ["viewer"],
            "department_ids": [first["id"], second["id"]],
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert {item["code"] for item in body["departments"]} == {"hq-test", "east-test"}

    listed = client.get("/api/v1/users", headers=headers)
    user = next(
        item for item in listed.json()["items"] if item["username"] == "multi_dept"
    )
    assert len(user["departments"]) == 2
