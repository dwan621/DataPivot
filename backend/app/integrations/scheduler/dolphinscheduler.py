from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.modules.warehouse.models import SchedulerRun, SchedulerWorkflow


class DolphinSchedulerError(RuntimeError):
    pass


class DolphinSchedulerAdapter:
    """DolphinScheduler REST adapter.

    DS is the control plane for full-profile scheduling; DataPivot owns the
    workflow definition and maps it to a DS SQL task. The API shape follows
    DolphinScheduler 3.4 (``/dolphinscheduler/projects/...``).
    """

    name = "ds"

    def __init__(
        self,
        db: Session,
        settings: Settings,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self._http = http_client or httpx.Client(
            base_url=settings.ds_api_url.rstrip("/"),
            timeout=settings.ds_timeout_s,
        )
        self._token: str | None = None

    # --------------------------------------------------------------- transport
    @staticmethod
    def _payload(response: httpx.Response) -> dict[str, Any]:
        try:
            payload: dict[str, Any] = response.json()
        except ValueError as exc:
            raise DolphinSchedulerError(
                f"DS 返回非 JSON: HTTP {response.status_code}"
            ) from exc
        if response.status_code >= 400:
            raise DolphinSchedulerError(
                f"HTTP {response.status_code}: {payload.get('msg') or payload}"
            )
        if payload.get("code") not in (0, None):
            raise DolphinSchedulerError(str(payload.get("msg") or payload))
        return payload

    def _login(self) -> str:
        response = self._http.post(
            "/dolphinscheduler/login",
            data={
                "userName": self.settings.ds_username,
                "userPassword": self.settings.ds_password,
            },
        )
        payload = self._payload(response)
        data = payload.get("data") or {}
        token = data.get("sessionId") or data.get("token")
        if not token:
            raise DolphinSchedulerError("DS 登录响应缺少 sessionId")
        self._token = str(token)
        return self._token

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        token = self._token or self._login()
        response = self._http.request(
            method, path, headers={"sessionId": token}, **kwargs
        )
        if response.status_code in (401, 403):
            token = self._login()
            response = self._http.request(
                method, path, headers={"sessionId": token}, **kwargs
            )
            if response.status_code in (401, 403):
                response = self._http.request(
                    method, path, headers={"token": token}, **kwargs
                )
        return self._payload(response)

    # ----------------------------------------------------------------- project
    def _project_code(self) -> str:
        if self.settings.ds_project_code:
            return self.settings.ds_project_code
        listing = self._request(
            "GET",
            "/dolphinscheduler/projects",
            params={
                "searchVal": self.settings.ds_project_name,
                "pageNo": 1,
                "pageSize": 10,
            },
        )
        data = listing.get("data") or {}
        for item in data.get("totalList", []) or []:
            if item.get("name") == self.settings.ds_project_name:
                return str(item.get("code"))
        created = self._request(
            "POST",
            "/dolphinscheduler/projects",
            params={
                "projectName": self.settings.ds_project_name,
                "description": "DataPivot managed project",
            },
        )
        data = created.get("data")
        code = data.get("code") if isinstance(data, dict) else data
        if not code:
            raise DolphinSchedulerError("DS 项目创建响应缺少 code")
        return str(code)

    # --------------------------------------------------------------- workflow
    def publish(self, workflow: SchedulerWorkflow) -> str:
        definition = dict(workflow.definition or {})
        existing = definition.get("ds_process_code") or workflow.external_id
        if existing:
            workflow.external_id = str(existing)
            workflow.adapter = "ds"
            self.db.commit()
            return str(existing)

        sql = definition.get("sql")
        if not sql:
            raise DolphinSchedulerError("工作流缺少 SQL，无法发布到 DS")
        project_code = self.settings.ds_project_code or self._project_code()
        task_code = uuid.uuid4().int % 10**15
        sql_type = "0" if sql.strip().lower().startswith("select") else "1"
        task = {
            "code": task_code,
            "name": workflow.name[:64],
            "version": 1,
            "description": "DataPivot ETL task",
            "delayTime": 0,
            "taskType": "SQL",
            "taskParams": {
                "type": "MYSQL",
                "datasource": definition.get(
                    "datasource_id", self.settings.ds_datasource_id
                ),
                "sql": sql,
                "sqlType": sql_type,
                "preStatements": [],
                "postStatements": [],
                "displayRows": 10,
                "localParams": [],
                "resourceList": [],
            },
            "flag": "YES",
            "taskPriority": "MEDIUM",
            "workerGroup": self.settings.ds_worker_group,
            "environmentCode": -1,
            "failRetryTimes": 0,
            "failRetryInterval": 1,
            "timeout": 0,
            "timeoutFlag": "CLOSE",
        }
        payload = {
            "name": workflow.name[:64],
            "description": "Managed by DataPivot",
            "globalParams": json.dumps([], ensure_ascii=False),
            "locations": json.dumps(
                [{"taskCode": task_code, "x": 100, "y": 100}],
                ensure_ascii=False,
            ),
            "taskDefinitionJson": json.dumps([task], ensure_ascii=False),
            "taskRelationJson": json.dumps(
                [
                    {
                        "name": "",
                        "preTaskCode": 0,
                        "preTaskVersion": 0,
                        "postTaskCode": task_code,
                        "postTaskVersion": 1,
                        "conditionType": "NONE",
                        "conditionParams": {},
                    }
                ],
                ensure_ascii=False,
            ),
            "executionType": "PARALLEL",
            "timeout": 0,
        }
        result = self._request(
            "POST",
            f"/dolphinscheduler/projects/{project_code}/workflow-definition",
            params=payload,
        )
        data = result.get("data")
        code = data.get("code") if isinstance(data, dict) else data
        if not code:
            raise DolphinSchedulerError("DS 工作流创建响应缺少 workflowDefinitionCode")

        self._request(
            "POST",
            f"/dolphinscheduler/projects/{project_code}"
            f"/workflow-definition/{code}/release",
            params={"releaseState": "ONLINE"},
        )

        definition["ds_process_code"] = str(code)
        definition["ds_project_code"] = project_code
        workflow.external_id = str(code)
        workflow.definition = definition
        workflow.adapter = "ds"
        workflow.published_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(workflow)
        return str(code)

    # ------------------------------------------------------------------- runs
    def trigger(self, workflow_id: str, params: dict) -> SchedulerRun:
        try:
            key = uuid.UUID(workflow_id)
        except ValueError as exc:
            raise DolphinSchedulerError(f"invalid workflow id: {workflow_id}") from exc
        workflow = self.db.get(SchedulerWorkflow, key)
        if workflow is None:
            raise DolphinSchedulerError(f"workflow not found: {workflow_id}")

        process_code = workflow.external_id or self.publish(workflow)
        definition = workflow.definition or {}
        project_code = (
            definition.get("ds_project_code")
            or self.settings.ds_project_code
            or self._project_code()
        )

        run = SchedulerRun(
            workflow_id=workflow.id,
            status="running",
            params=params,
            started_at=datetime.now(UTC),
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        try:
            result = self._request(
                "POST",
                f"/dolphinscheduler/projects/{project_code}"
                "/executors/start-workflow-instance",
                params={
                    "workflowDefinitionCode": process_code,
                    "scheduleTime": "",
                    "failureStrategy": "CONTINUE",
                    "warningType": "NONE",
                    "execType": "START_PROCESS",
                    "startParams": json.dumps(params, ensure_ascii=False),
                    "workerGroup": self.settings.ds_worker_group,
                    "tenantCode": self.settings.ds_tenant,
                    "environmentCode": -1,
                    "processInstancePriority": "MEDIUM",
                    "runMode": "RUN_MODE_SERIAL",
                },
            )
            data = result.get("data")
            if isinstance(data, list):
                instance_id = data[0] if data else None
            elif isinstance(data, dict):
                instance_id = (
                    data.get("workflowInstanceId")
                    or data.get("processInstanceId")
                    or data.get("id")
                )
            else:
                instance_id = data
            run.external_run_id = str(instance_id) if instance_id else None
        except Exception as exc:
            run.status = "failed"
            run.error = f"{type(exc).__name__}: {exc}"
            run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        return run

    def sync(self, run: SchedulerRun) -> SchedulerRun:
        if not run.external_run_id:
            return run
        workflow = self.db.get(SchedulerWorkflow, run.workflow_id)
        if workflow is None:
            return run
        definition = workflow.definition or {}
        project_code = (
            definition.get("ds_project_code")
            or self.settings.ds_project_code
            or self._project_code()
        )
        result = self._request(
            "GET",
            f"/dolphinscheduler/projects/{project_code}"
            f"/workflow-instances/{run.external_run_id}",
        )
        data = result.get("data") or {}
        state = str(data.get("state", ""))
        mapping = {
            "SUCCESS": "succeeded",
            "FAILURE": "failed",
            "KILL": "cancelled",
            "STOP": "cancelled",
            "RUNNING_EXECUTION": "running",
            "WAITING_THREAD": "running",
            "READY_PAUSE": "running",
            "PAUSE": "paused",
        }
        run.status = mapping.get(state, run.status)
        if run.status in {"succeeded", "failed", "cancelled"}:
            run.finished_at = datetime.now(UTC)
        if run.status == "failed":
            run.error = str(data.get("failureStrategy") or state)
        self.db.commit()
        self.db.refresh(run)
        return run
