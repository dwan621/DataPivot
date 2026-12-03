from __future__ import annotations

from datetime import UTC, datetime, timedelta


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_asset_permission_request_and_grant(client, admin_token):
    headers = _headers(admin_token)
    directory = client.post(
        "/api/v1/asset-directories",
        json={"name": "授权目录", "code": "grant_dir"},
        headers=headers,
    ).json()
    asset = client.post(
        "/api/v1/assets",
        json={
            "directory_id": directory["id"],
            "name": "合同资产",
            "code": "contract_asset",
            "asset_type": "table",
            "resource_id": "table-1",
        },
        headers=headers,
    ).json()

    now = datetime.now(UTC)
    request = client.post(
        f"/api/v1/assets/{asset['id']}/permission-requests",
        json={
            "permissions": ["query", "download"],
            "valid_from": now.isoformat(),
            "valid_to": (now + timedelta(days=30)).isoformat(),
            "reason": "项目分析",
        },
        headers=headers,
    )
    assert request.status_code == 201, request.text

    approved = client.post(
        f"/api/v1/asset-permission-requests/{request.json()['id']}/approve",
        headers=headers,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    grants = client.get(
        "/api/v1/asset-grants", params={"asset_id": asset["id"]}, headers=headers
    )
    assert grants.status_code == 200, grants.text
    assert grants.json()[0]["status"] == "active"

    checked = client.get(
        f"/api/v1/asset-grants/check/{asset['id']}", headers=headers
    )
    assert checked.status_code == 200, checked.text
    assert checked.json()["allowed"] is True
    assert "download" in checked.json()["permissions"]

    revoked = client.post(
        f"/api/v1/asset-grants/{grants.json()[0]['id']}/revoke", headers=headers
    )
    assert revoked.status_code == 200, revoked.text
    checked = client.get(
        f"/api/v1/asset-grants/check/{asset['id']}", headers=headers
    )
    assert checked.json()["allowed"] is False
