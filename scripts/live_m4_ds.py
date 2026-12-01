"""Live M4 acceptance: publish, trigger and verify a DolphinScheduler task.

Prerequisites:
- DolphinScheduler API on 127.0.0.1:12345 with admin/dolphinscheduler123
- DS metadata schema initialized in PostgreSQL
- MySQL source seeded; DS datasource id points at it
- probe table `datapivot_source.ds_probe`

Run: cd backend && uv run python ../scripts/live_m4_ds.py
"""

from __future__ import annotations

import os
import sys
import time

import pymysql

from app.config import Settings
from app.db import get_session_factory
from app.integrations.scheduler.dolphinscheduler import DolphinSchedulerAdapter
from app.modules.warehouse.models import SchedulerWorkflow

DS_DATASOURCE_ID = int(os.getenv("DS_DATASOURCE_ID", "2"))
MYSQL_PORT = int(os.getenv("LIVE_MYSQL_PORT", "13307"))
PROBE_TABLE = "ds_probe"


def _fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def main() -> int:
    settings = Settings(
        secret_key="live-m4-ds-secret-key-32-characters",
        scheduler_adapter="ds",
        ds_api_url="http://127.0.0.1:12345",
        ds_username="admin",
        ds_password="dolphinscheduler123",
        ds_project_name="datapivot",
        ds_datasource_id=DS_DATASOURCE_ID,
        ds_tenant="default",
        ds_worker_group="default",
        ds_timeout_s=60,
    )

    with get_session_factory()() as db:
        workflow = SchedulerWorkflow(
            name=f"ds_probe_{int(time.time())}",
            type="etl",
            adapter="local",
            definition={
                "sql": (
                    f"INSERT INTO {PROBE_TABLE} (payment_id, payment_amount) "
                    "SELECT payment_id, payment_amount FROM payment LIMIT 10"
                )
            },
        )
        db.add(workflow)
        db.commit()
        db.refresh(workflow)

        adapter = DolphinSchedulerAdapter(db, settings)
        process_code = adapter.publish(workflow)
        print(
            f"published: process_code={process_code} "
            f"project={workflow.definition.get('ds_project_code')}"
        )

        run = adapter.trigger(str(workflow.id), {"biz_date": "2026-12-01"})
        print(f"triggered: status={run.status} instance={run.external_run_id}")
        if run.status != "running" or not run.external_run_id:
            _fail(f"trigger failed: {run.error}")

        deadline = time.time() + 240
        while time.time() < deadline:
            run = adapter.sync(run)
            print(f"instance status={run.status}")
            if run.status in {"succeeded", "failed", "cancelled"}:
                break
            time.sleep(5)
        else:
            _fail("DolphinScheduler instance did not finish in 240s")

        if run.status != "succeeded":
            _fail(f"DolphinScheduler run {run.status}: {run.error}")

        connection = pymysql.connect(
            host="127.0.0.1",
            port=MYSQL_PORT,
            user="datapivot_src",
            password="datapivot_src",
            database="datapivot_source",
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) AS total FROM {PROBE_TABLE}")
                total = int(cursor.fetchone()["total"])
        finally:
            connection.close()
        print(f"probe rows={total}")
        if total < 10:
            _fail("DS SQL task did not load probe rows")

    print("M4 DS live E2E: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
