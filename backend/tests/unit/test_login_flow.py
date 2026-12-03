from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _enable(monkeypatch, **values):
    from app.config import get_settings

    settings = get_settings()
    for key, value in values.items():
        monkeypatch.setattr(settings, key, value)


def test_captcha_login_and_department_selection(client, seed_runner, monkeypatch):
    seed_runner()
    _enable(
        monkeypatch,
        captcha_enabled=True,
        require_department_selection=True,
    )

    captcha = client.get("/api/v1/auth/captcha")
    assert captcha.status_code == 200, captcha.text
    body = captcha.json()
    assert body["captcha_id"]
    assert body["image"].startswith("<svg")
    assert body["debug_code"]

    missing = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "123456"},
    )
    assert missing.status_code == 400, missing.text

    wrong = client.post(
        "/api/v1/auth/login",
        json={
            "username": "admin",
            "password": "123456",
            "captcha_id": body["captcha_id"],
            "captcha_code": "XXXX",
        },
    )
    assert wrong.status_code == 400, wrong.text

    needs_department = client.post(
        "/api/v1/auth/login",
        json={
            "username": "admin",
            "password": "123456",
            "captcha_id": body["captcha_id"],
            "captcha_code": body["debug_code"],
        },
    )
    assert needs_department.status_code == 409, needs_department.text
    departments = needs_department.json()["details"]["departments"]
    assert {item["code"] for item in departments} >= {"hq", "east"}

    selected = next(item for item in departments if item["code"] == "east")
    login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "admin",
            "password": "123456",
            "captcha_id": body["captcha_id"],
            "captcha_code": body["debug_code"],
            "department_id": selected["id"],
        },
    )
    assert login.status_code == 200, login.text
    tokens = login.json()
    assert tokens["active_department_id"] == selected["id"]

    me = client.get("/api/v1/auth/me", headers=_headers(tokens["access_token"]))
    assert me.status_code == 200, me.text
    assert me.json()["active_department_id"] == selected["id"]
    assert {item["code"] for item in me.json()["departments"]} >= {"hq", "east"}


def test_switch_department_issues_new_token(client, seed_runner, monkeypatch):
    seed_runner()
    _enable(monkeypatch, captcha_enabled=False, require_department_selection=False)
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "123456"},
    )
    assert login.status_code == 200, login.text
    tokens = login.json()

    me = client.get("/api/v1/auth/me", headers=_headers(tokens["access_token"]))
    departments = me.json()["departments"]
    target = next(item for item in departments if item["code"] == "east")

    switched = client.post(
        "/api/v1/auth/switch-department",
        json={"department_id": target["id"]},
        headers=_headers(tokens["access_token"]),
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["active_department_id"] == target["id"]


def test_registration_toggle(client, seed_runner, monkeypatch):
    seed_runner()
    _enable(monkeypatch, captcha_enabled=False, registration_enabled=False)
    disabled = client.post(
        "/api/v1/auth/register",
        json={
            "username": "new_user",
            "password": "123456",
            "display_name": "新用户",
        },
    )
    assert disabled.status_code == 403, disabled.text

    _enable(monkeypatch, registration_enabled=True)
    created = client.post(
        "/api/v1/auth/register",
        json={
            "username": "new_user",
            "password": "123456",
            "display_name": "新用户",
            "email": "new@example.com",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["access_token"]

    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "username": "new_user",
            "password": "123456",
            "display_name": "新用户",
        },
    )
    assert duplicate.status_code == 409, duplicate.text
