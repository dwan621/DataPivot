from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _department(client, token: str) -> str:
    response = client.post(
        "/api/v1/departments",
        json={"name": "数据管理部", "code": "data-mgmt"},
        headers=_headers(token),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_approval_ticket_lifecycle(client, admin_token):
    headers = _headers(admin_token)
    department_id = _department(client, admin_token)

    created = client.post(
        "/api/v1/approvals",
        json={
            "ticket_type": "asset_permission",
            "business_id": "asset-1",
            "title": "申请查询合同资产",
            "department_id": department_id,
            "payload": {"permissions": ["query"], "days": 30},
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    ticket = created.json()
    assert ticket["status"] == "pending"

    pending = client.get(
        "/api/v1/approvals", params={"status": "pending"}, headers=headers
    )
    assert pending.status_code == 200, pending.text
    assert any(item["id"] == ticket["id"] for item in pending.json()["items"])

    approved = client.post(
        f"/api/v1/approvals/{ticket['id']}/approve",
        json={"note": "同意"},
        headers=headers,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    again = client.post(
        f"/api/v1/approvals/{ticket['id']}/approve",
        json={"note": "重复审批"},
        headers=headers,
    )
    assert again.status_code == 409, again.text

    detail = client.get(f"/api/v1/approvals/{ticket['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert [action["action"] for action in detail.json()["actions"]] == ["approve"]


def test_approval_reject_and_cancel(client, admin_token):
    headers = _headers(admin_token)
    department_id = _department(client, admin_token)

    rejected = client.post(
        "/api/v1/approvals",
        json={
            "ticket_type": "api_review",
            "business_id": "api-1",
            "title": "审核 API",
            "department_id": department_id,
            "payload": {},
        },
        headers=headers,
    ).json()
    response = client.post(
        f"/api/v1/approvals/{rejected['id']}/reject",
        json={"note": "口径不一致"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"

    cancelled = client.post(
        "/api/v1/approvals",
        json={
            "ticket_type": "api_review",
            "business_id": "api-2",
            "title": "审核 API 2",
            "department_id": department_id,
            "payload": {},
        },
        headers=headers,
    ).json()
    response = client.post(
        f"/api/v1/approvals/{cancelled['id']}/cancel",
        json={"note": "撤回"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"


def test_approval_requires_manage_permission(client, admin_token):
    department_id = _department(client, admin_token)

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "engineer", "password": "123456"},
    )
    assert login.status_code == 200, login.text
    engineer_headers = _headers(login.json()["access_token"])

    created = client.post(
        "/api/v1/approvals",
        json={
            "ticket_type": "asset_permission",
            "business_id": "asset-2",
            "title": "工程师申请",
            "department_id": department_id,
            "payload": {},
        },
        headers=engineer_headers,
    )
    assert created.status_code == 201, created.text

    forbidden = client.post(
        f"/api/v1/approvals/{created.json()['id']}/approve",
        json={"note": "越权"},
        headers=engineer_headers,
    )
    assert forbidden.status_code == 403, forbidden.text
