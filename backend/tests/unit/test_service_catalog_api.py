from __future__ import annotations

from datetime import UTC, datetime, timedelta


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_service_lifecycle_subscription_and_push(client, admin_token):
    headers = _headers(admin_token)
    directory = client.post(
        "/api/v1/service-directories",
        json={"name": "合同接口", "code": "contract_api"},
        headers=headers,
    )
    assert directory.status_code == 201, directory.text

    application = client.post(
        "/api/v1/service-applications",
        json={"name": "调用方应用", "code": "consumer_app", "owner": "admin"},
        headers=headers,
    )
    assert application.status_code == 201, application.text
    assert application.json()["app_secret"]

    api = client.post(
        "/api/v1/data-apis",
        json={
            "name": "合同查询接口",
            "code": "api_contract",
            "type": "sql",
            "mode": "script",
            "request_path": "/contract",
            "sql_template": "SELECT 1",
            "directory_id": directory.json()["id"],
        },
        headers=headers,
    )
    assert api.status_code == 201, api.text

    submitted = client.post(
        "/api/v1/data-apis/api_contract/submit-review", headers=headers
    )
    assert submitted.status_code == 200, submitted.text
    approved = client.post("/api/v1/data-apis/api_contract/approve", headers=headers)
    assert approved.status_code == 200, approved.text
    published = client.post("/api/v1/data-apis/api_contract/publish", headers=headers)
    assert published.status_code == 200, published.text
    market = client.get("/api/v1/data-service-market", headers=headers)
    assert market.status_code == 200, market.text
    assert any(item["code"] == "api_contract" for item in market.json())

    now = datetime.now(UTC)
    subscription = client.post(
        "/api/v1/api-subscriptions",
        json={
            "api_code": "api_contract",
            "application_id": application.json()["id"],
            "valid_from": now.isoformat(),
            "valid_to": (now + timedelta(days=30)).isoformat(),
            "reason": "联调",
        },
        headers=headers,
    )
    assert subscription.status_code == 201, subscription.text
    activated = client.post(
        f"/api/v1/api-subscriptions/{subscription.json()['id']}/approve",
        headers=headers,
    )
    assert activated.status_code == 200, activated.text
    assert activated.json()["status"] == "active"

    push = client.post(
        "/api/v1/push-applications",
        json={
            "source_table": "app_contract_test",
            "target_application_id": application.json()["id"],
            "valid_from": now.isoformat(),
            "valid_to": (now + timedelta(days=30)).isoformat(),
            "reason": "外部推送",
        },
        headers=headers,
    )
    assert push.status_code == 201, push.text
    approved_push = client.post(
        f"/api/v1/push-applications/{push.json()['id']}/approve", headers=headers
    )
    assert approved_push.status_code == 200, approved_push.text

    task = client.post(
        "/api/v1/push-tasks",
        params={"application_id": push.json()["id"]},
        json={"name": "合同推送任务"},
        headers=headers,
    )
    assert task.status_code == 201, task.text
    delivery = client.post(
        f"/api/v1/push-tasks/{task.json()['id']}/execute", headers=headers
    )
    assert delivery.status_code == 200, delivery.text
    assert delivery.json()["rows"] == 100
