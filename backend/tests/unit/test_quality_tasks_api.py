from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class FakeDoris:
    def execute(self, sql: str, params=None) -> list[dict]:
        return [{"failed_rows": 0}]


def test_quality_task_run_and_issue_flow(client, admin_token, app):
    headers = _headers(admin_token)
    templates = client.get("/api/v1/quality/templates", headers=headers)
    assert templates.status_code == 200, templates.text
    assert len(templates.json()) == 10

    rule = client.post(
        "/api/v1/quality/rules",
        json={
            "name": "项目ID非空",
            "table_name": "ods_project",
            "column_name": "project_id",
            "rule_type": "not_null",
            "config": {},
        },
        headers=headers,
    )
    assert rule.status_code == 201, rule.text

    task = client.post(
        "/api/v1/quality/tasks",
        json={"name": "项目质量任务", "table_name": "ods_project"},
        headers=headers,
    )
    assert task.status_code == 201, task.text

    from app.modules.governance.quality_router import get_doris_client

    app.dependency_overrides[get_doris_client] = lambda: FakeDoris()
    run = client.post(
        f"/api/v1/quality/tasks/{task.json()['id']}/run", headers=headers
    )
    assert run.status_code == 200, run.text
    assert run.json()["status"] == "succeeded"
    assert run.json()["passed_rules"] == 1

    results = client.get(
        f"/api/v1/quality/task-runs/{run.json()['id']}/results", headers=headers
    )
    assert results.status_code == 200, results.text
    assert results.json()[0]["passed"] is True

    issue = client.post(
        "/api/v1/quality/issues",
        json={
            "code": "issue_1",
            "title": "项目ID为空",
            "task_id": task.json()["id"],
            "primary_key": "project_id",
        },
        headers=headers,
    )
    assert issue.status_code == 201, issue.text

    data = client.post(
        f"/api/v1/quality/issues/{issue.json()['id']}/data",
        json={"rows": 10, "mismatched_rows": 2},
        headers=headers,
    )
    assert data.status_code == 200, data.text

    whitelist = client.post(
        f"/api/v1/quality/issues/{issue.json()['id']}/whitelist",
        json={"reason": "历史数据"},
        headers=headers,
    )
    assert whitelist.status_code == 200, whitelist.text
    reviewed = client.post(
        f"/api/v1/quality/whitelists/{whitelist.json()['id']}/review",
        json={"approved": True},
        headers=headers,
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "approved"

    special = client.post(
        "/api/v1/quality/special-tasks",
        json={"name": "合同专项", "code": "special_contract"},
        headers=headers,
    )
    assert special.status_code == 201, special.text
