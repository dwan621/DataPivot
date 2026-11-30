from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import Settings
from app.integrations.scheduler.dolphinscheduler import DolphinSchedulerAdapter
from app.modules.warehouse.models import SchedulerWorkflow


def test_ds_adapter_publish_trigger_and_sync(db_session: Any) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if path.endswith("/login"):
            return httpx.Response(
                200, json={"code": 0, "data": {"sessionId": "session-1"}}
            )
        if path.endswith("/workflow-definition") and request.method == "POST":
            return httpx.Response(200, json={"code": 0, "data": {"code": 9001}})
        if path.endswith("/release"):
            return httpx.Response(200, json={"code": 0, "data": True})
        if path.endswith("/executors/start-workflow-instance"):
            return httpx.Response(
                200, json={"code": 0, "data": {"workflowInstanceId": 7001}}
            )
        if "/workflow-instances/" in path:
            return httpx.Response(200, json={"code": 0, "data": {"state": "SUCCESS"}})
        return httpx.Response(404, json={"code": 1, "msg": "unexpected"})

    settings = Settings(
        secret_key="ds-adapter-test-secret-key-32-characters",
        ds_api_url="http://ds.test",
        ds_project_code="123",
    )
    client = httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://ds.test"
    )
    adapter = DolphinSchedulerAdapter(db_session, settings, http_client=client)

    workflow = SchedulerWorkflow(
        name="etl_payment",
        type="etl",
        adapter="local",
        definition={"sql": "INSERT INTO dwd_payment SELECT * FROM ods_payment"},
    )
    db_session.add(workflow)
    db_session.commit()
    db_session.refresh(workflow)

    code = adapter.publish(workflow)
    assert code == "9001"
    assert workflow.external_id == "9001"
    assert workflow.adapter == "ds"
    assert workflow.definition["ds_process_code"] == "9001"
    assert workflow.published_at is not None

    publish_request = next(
        request
        for request in seen
        if request.url.path.endswith("/workflow-definition")
        and request.method == "POST"
    )
    body = dict(publish_request.url.params)
    task = json.loads(body["taskDefinitionJson"])[0]
    assert task["taskType"] == "SQL"
    assert "INSERT INTO dwd_payment" in task["taskParams"]["sql"]
    assert publish_request.headers["sessionId"] == "session-1"

    run = adapter.trigger(str(workflow.id), {"biz_date": "2026-11-30"})
    assert run.status == "running"
    assert run.external_run_id == "7001"

    run = adapter.sync(run)
    assert run.status == "succeeded"
    assert run.finished_at is not None
