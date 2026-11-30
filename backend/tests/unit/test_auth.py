from app.security.jwt import create_access_token


def login(client, username: str, password: str = "DataPivot@2026") -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_login_success(client, seeded_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "ops", "password": "DataPivot@2026"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["expires_in"] > 0


def test_login_wrong_password(client, seeded_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "ops", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_access_token_required(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_refresh_token_cannot_be_used_as_access(client, seeded_user):
    tokens = login(client, "ops")
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['refresh_token']}"},
    )
    assert response.status_code == 401


def test_expired_access_token_rejected(client, seeded_user):
    token = create_access_token(
        subject=str(seeded_user.id),
        roles=["ops"],
        permissions=["ops:read"],
        ttl_minutes=-1,
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_me_returns_roles_and_permissions(client, seeded_user):
    tokens = login(client, "ops")
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "ops"
    assert body["roles"] == ["ops"]
    assert "ops:read" in body["permissions"]
