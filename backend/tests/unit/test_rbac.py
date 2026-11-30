def login_token(client, username: str, password: str = "DataPivot@2026") -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_viewer_cannot_list_users(client, seed_runner):
    seed_runner()
    token = login_token(client, "viewer")
    response = client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_admin_can_list_users(client, seed_runner):
    seed_runner()
    token = login_token(client, "admin")
    response = client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    usernames = {user["username"] for user in response.json()["items"]}
    assert {"admin", "ops", "engineer", "analyst", "viewer"} <= usernames


def test_seed_is_idempotent(seed_runner):
    seed_runner()
    seed_runner()
    assert seed_runner.user_count() == 5


def test_admin_can_create_user(client, seed_runner):
    seed_runner()
    token = login_token(client, "admin")
    response = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "newuser",
            "password": "NewUser@2026",
            "display_name": "新用户",
            "email": "newuser@example.com",
            "roles": ["viewer"],
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["username"] == "newuser"
    assert response.json()["roles"] == ["viewer"]
