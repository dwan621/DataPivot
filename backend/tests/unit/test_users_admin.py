import uuid


def test_user_and_role_admin_flow(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    username = f"user{uuid.uuid4().hex[:8]}"

    created = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": username,
            "password": "123456",
            "display_name": "测试用户",
            "roles": ["viewer"],
        },
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]

    disabled = client.put(
        f"/api/v1/users/{user_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    reset = client.post(
        f"/api/v1/users/{user_id}/reset-password",
        headers=headers,
        json={"password": "abc123"},
    )
    assert reset.status_code == 204

    blocked = client.post(
        "/api/v1/auth/login", json={"username": username, "password": "abc123"}
    )
    assert blocked.status_code == 401

    enabled = client.put(
        f"/api/v1/users/{user_id}", headers=headers, json={"is_active": True}
    )
    assert enabled.status_code == 200
    login = client.post(
        "/api/v1/auth/login", json={"username": username, "password": "abc123"}
    )
    assert login.status_code == 200

    permissions = client.get("/api/v1/permissions", headers=headers)
    assert permissions.status_code == 200
    assert any(
        item["code"] == "system:admin" for item in permissions.json()["items"]
    )

    role_code = f"role{uuid.uuid4().hex[:8]}"
    role = client.post(
        "/api/v1/roles",
        headers=headers,
        json={
            "code": role_code,
            "name": "测试角色",
            "permissions": ["catalog:read"],
        },
    )
    assert role.status_code == 201, role.text
    role_id = role.json()["id"]

    updated = client.put(
        f"/api/v1/roles/{role_id}",
        headers=headers,
        json={"permissions": ["catalog:read", "metric:read"]},
    )
    assert updated.status_code == 200
    assert updated.json()["permissions"] == ["catalog:read", "metric:read"]
