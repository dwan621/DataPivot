from __future__ import annotations

from dataclasses import dataclass, field

from app.modules.workflow.executors import NodeResult


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _payload(code: str = "wf_demo") -> dict:
    return {
        "name": "测试离线工作流",
        "code": code,
        "type": "offline_dev",
        "description": "测试 DAG 执行",
        "global_vars": {"biz_date": "2026-12-01"},
        "nodes": [
            {
                "node_key": "extract",
                "node_type": "sql_script",
                "name": "抽取",
                "config": {"sql": "SELECT 1"},
            },
            {
                "node_key": "load",
                "node_type": "sql_script",
                "name": "装载",
                "config": {"sql": "SELECT 2"},
            },
        ],
        "edges": [{"source_node_key": "extract", "target_node_key": "load"}],
    }


@dataclass
class RecordingExecutor:
    calls: list[str] = field(default_factory=list)

    def execute(self, context) -> NodeResult:
        self.calls.append(context.node.node_key)
        return NodeResult(rows_read=1, rows_written=1, log=f"ran {context.node.node_key}")


def test_workflow_crud_validate_and_run(client, admin_token, app):
    headers = _headers(admin_token)

    created = client.post("/api/v1/workflows", json=_payload(), headers=headers)
    assert created.status_code == 201, created.text
    workflow = created.json()
    workflow_id = workflow["id"]
    assert [node["node_key"] for node in workflow["nodes"]] == ["extract", "load"]

    listed = client.get("/api/v1/workflows", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == workflow_id for item in listed.json()["items"])

    validated = client.post(
        f"/api/v1/workflows/{workflow_id}/validate", headers=headers
    )
    assert validated.status_code == 200, validated.text
    assert validated.json()["valid"] is True

    from app.modules.workflow.router import get_executor_registry

    executor = RecordingExecutor()
    app.dependency_overrides[get_executor_registry] = lambda: {
        "sql_script": executor,
        "data_sync": executor,
        "quality_task": executor,
        "data_push": executor,
    }

    run = client.post(
        f"/api/v1/workflows/{workflow_id}/run",
        json={"params": {"biz_date": "2026-12-02"}},
        headers=headers,
    )
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["status"] == "success"
    assert [node["node_key"] for node in body["node_runs"]] == ["extract", "load"]
    assert executor.calls == ["extract", "load"]

    runs = client.get(f"/api/v1/workflows/{workflow_id}/runs", headers=headers)
    assert runs.status_code == 200, runs.text
    assert any(item["id"] == body["id"] for item in runs.json()["items"])


def test_workflow_update_replaces_definition_with_same_keys(client, admin_token):
    headers = _headers(admin_token)
    created = client.post(
        "/api/v1/workflows", json=_payload("wf_update"), headers=headers
    )
    assert created.status_code == 201, created.text
    workflow_id = created.json()["id"]

    updated = _payload("wf_update")
    updated["nodes"].append(
        {
            "node_key": "report",
            "node_type": "sql_script",
            "name": "报表",
            "config": {"sql": "SELECT 3"},
            "position_x": 120,
            "position_y": 80,
        }
    )
    updated["edges"].append(
        {"source_node_key": "load", "target_node_key": "report"}
    )
    response = client.put(
        f"/api/v1/workflows/{workflow_id}",
        json={"nodes": updated["nodes"], "edges": updated["edges"]},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    detail = client.get(f"/api/v1/workflows/{workflow_id}", headers=headers).json()
    assert [node["node_key"] for node in detail["nodes"]] == [
        "extract",
        "load",
        "report",
    ]
    assert detail["edges"] == [
        {"source_node_key": "extract", "target_node_key": "load"},
        {"source_node_key": "load", "target_node_key": "report"},
    ]
    assert detail["nodes"][2]["position_x"] == 120


def test_cycle_and_invalid_edges_are_rejected(client, admin_token):
    headers = _headers(admin_token)
    payload = _payload("wf_cycle")
    payload["edges"] = [
        {"source_node_key": "extract", "target_node_key": "load"},
        {"source_node_key": "load", "target_node_key": "extract"},
    ]
    response = client.post("/api/v1/workflows", json=payload, headers=headers)
    assert response.status_code == 400, response.text
    assert response.json()["title"] == "cycle"

    missing = _payload("wf_missing")
    missing["edges"] = [{"source_node_key": "extract", "target_node_key": "nope"}]
    response = client.post("/api/v1/workflows", json=missing, headers=headers)
    assert response.status_code == 400, response.text
    assert response.json()["title"] == "invalid_edge"


def test_workflow_status_toggle(client, admin_token):
    headers = _headers(admin_token)
    workflow = client.post(
        "/api/v1/workflows", json=_payload("wf_status"), headers=headers
    ).json()

    disabled = client.post(
        f"/api/v1/workflows/{workflow['id']}/status",
        json={"status": "disabled"},
        headers=headers,
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["status"] == "disabled"


def test_realtime_start_tick_stop(client, admin_token, app):
    headers = _headers(admin_token)
    payload = {
        "name": "实时同步测试",
        "code": "wf_realtime",
        "type": "realtime_sync",
        "nodes": [
            {
                "node_key": "sync",
                "node_type": "data_sync",
                "name": "实时同步",
                "config": {"datasource_id": "00000000-0000-0000-0000-000000000000"},
            }
        ],
        "edges": [],
    }
    workflow = client.post("/api/v1/workflows", json=payload, headers=headers).json()

    from app.modules.workflow.router import get_executor_registry

    executor = RecordingExecutor()
    app.dependency_overrides[get_executor_registry] = lambda: {
        "data_sync": executor,
        "sql_script": executor,
        "quality_task": executor,
        "data_push": executor,
    }

    started = client.post(
        f"/api/v1/workflows/{workflow['id']}/realtime/start", headers=headers
    )
    assert started.status_code == 200, started.text

    ticked = client.post(
        f"/api/v1/workflows/{workflow['id']}/realtime/tick", headers=headers
    )
    assert ticked.status_code == 200, ticked.text
    assert ticked.json()["rows_read"] == 1

    status = client.get(
        f"/api/v1/workflows/{workflow['id']}/realtime/status", headers=headers
    )
    assert status.status_code == 200, status.text
    assert status.json()["rows_written"] == 1

    stopped = client.post(
        f"/api/v1/workflows/{workflow['id']}/realtime/stop", headers=headers
    )
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["status"] == "disabled"
