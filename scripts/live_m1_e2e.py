"""Live M1 acceptance: MySQL -> Doris ODS -> metric query -> Q&A.

Prerequisites:
- backend running on DATAPIVOT_BASE_URL (default http://127.0.0.1:8001)
- MySQL source seeded (scripts/generate_seed.py)
- Doris FE/BE running and database `datapivot` created

Run: uv run python scripts/live_m1_e2e.py
"""

from __future__ import annotations

import os
import sys
import time
from datetime import date

import httpx
import pymysql

BASE_URL = os.getenv("DATAPIVOT_BASE_URL", "http://127.0.0.1:8001")
MYSQL_DSN = os.getenv(
    "MYSQL_SOURCE_URL",
    "mysql+pymysql://datapivot_src:datapivot_src@127.0.0.1:13307/datapivot_source",
)
DORIS_HOST = os.getenv("DORIS_HOST", "127.0.0.1")
DORIS_PORT = int(os.getenv("DORIS_PORT", "9030"))
DORIS_DATABASE = os.getenv("DORIS_DATABASE", "datapivot")
TARGET_TABLE = "ods_payment"

METRIC_SQL = (
    "SELECT DATE_FORMAT(payment_date, '%Y-%m') AS stat_month, "
    "COUNT(*) AS payment_count "
    "FROM ods_payment "
    "WHERE payment_date BETWEEN :start_month AND :end_month {{filters}} "
    "GROUP BY DATE_FORMAT(payment_date, '%Y-%m') "
    "ORDER BY stat_month"
)


def _fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def main() -> int:
    with httpx.Client(base_url=BASE_URL, timeout=120.0) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "DataPivot@2026"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        datasources = client.get("/api/v1/datasources", headers=headers)
        datasources.raise_for_status()
        datasource = next(
            (item for item in datasources.json() if item["name"] == "local-mysql-84"),
            None,
        )
        if datasource is None:
            created = client.post(
                "/api/v1/datasources",
                headers=headers,
                json={
                    "name": "local-mysql-84",
                    "host": "127.0.0.1",
                    "port": 13307,
                    "database": "datapivot_source",
                    "username": "datapivot_src",
                    "password": "datapivot_src",
                },
            )
            created.raise_for_status()
            datasource = created.json()
        print(f"datasource: {datasource['name']} ({datasource['id']})")

        task = client.post(
            "/api/v1/ingestion/tasks",
            headers=headers,
            json={
                "name": f"payment-live-{int(time.time())}",
                "datasource_id": datasource["id"],
                "source_table": "payment",
                "target_table": TARGET_TABLE,
                "mode": "full",
                "mapping": {},
                "transform": {},
            },
        )
        task.raise_for_status()
        run = client.post(
            f"/api/v1/ingestion/tasks/{task.json()['id']}/run", headers=headers
        )
        run.raise_for_status()
        run_body = run.json()
        print(
            f"ingestion: status={run_body['status']} "
            f"read={run_body['rows_read']} written={run_body['rows_written']}"
        )
        if run_body["status"] != "succeeded":
            _fail(f"ingestion failed: {run_body.get('error')}")
        if run_body["rows_written"] <= 0:
            _fail("ingestion wrote no rows")

        connection = pymysql.connect(
            host=DORIS_HOST,
            port=DORIS_PORT,
            user="root",
            password="",
            database=DORIS_DATABASE,
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) AS total FROM {TARGET_TABLE}")
                total = int(cursor.fetchone()["total"])
        finally:
            connection.close()
        print(f"doris: {TARGET_TABLE} rows={total}")
        if total != run_body["rows_written"]:
            _fail("Doris row count does not match ingestion result")

        suffix = int(time.time())
        model = client.post(
            "/api/v1/warehouse/models",
            headers=headers,
            json={
                "name": f"dwd_payment_live_{suffix}",
                "layer": "dwd",
                "description": "live e2e payment detail",
                "columns": [
                    {"name": "payment_id", "type": "VARCHAR(64)", "nullable": False},
                    {"name": "project_id", "type": "VARCHAR(32)", "nullable": True},
                    {
                        "name": "payment_amount",
                        "type": "DECIMAL(18,2)",
                        "nullable": True,
                    },
                    {"name": "stat_month", "type": "DATE", "nullable": False},
                ],
                "partition_column": "stat_month",
            },
        )
        model.raise_for_status()
        model_body = model.json()
        ddl = client.post(
            f"/api/v1/warehouse/models/{model_body['id']}/create-table",
            headers=headers,
        )
        ddl.raise_for_status()
        print(f"warehouse model: {model_body['name']}")

        etl = client.post(
            "/api/v1/warehouse/etl-tasks",
            headers=headers,
            json={
                "name": f"dwd_payment_live_{suffix}",
                "target_table": model_body["name"],
                "sql": (
                    f"INSERT INTO {model_body['name']} "
                    "SELECT payment_id, project_id, payment_amount, "
                    "CAST(DATE_FORMAT(payment_date, '%Y-%m-01') AS DATE) AS stat_month "
                    "FROM ods_payment"
                ),
            },
        )
        etl.raise_for_status()
        etl_body = etl.json()
        published = client.post(
            f"/api/v1/warehouse/etl-tasks/{etl_body['id']}/publish",
            headers=headers,
        )
        published.raise_for_status()
        etl_run = client.post(
            f"/api/v1/warehouse/etl-tasks/{etl_body['id']}/run",
            headers=headers,
        )
        etl_run.raise_for_status()
        etl_run_body = etl_run.json()
        print(f"etl: status={etl_run_body['status']}")
        if etl_run_body["status"] != "succeeded":
            _fail(f"etl failed: {etl_run_body.get('error')}")

        connection = pymysql.connect(
            host=DORIS_HOST,
            port=DORIS_PORT,
            user="root",
            password="",
            database=DORIS_DATABASE,
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) AS total FROM {model_body['name']}")
                dwd_total = int(cursor.fetchone()["total"])
        finally:
            connection.close()
        print(f"doris: {model_body['name']} rows={dwd_total}")
        if dwd_total <= 0:
            _fail("DWD table is empty after ETL")


        metric = client.post(
            "/api/v1/metrics",
            headers=headers,
            json={
                "code": "payment_count",
                "name": "回款笔数",
                "type": "atomic",
                "description": "按回款日期统计的回款笔数",
                "formula": "COUNT(payment_id)",
                "sql_template": METRIC_SQL,
                "source_tables": [TARGET_TABLE],
                "dimensions": [],
            },
        )
        assert metric.status_code in {201, 409}, metric.text

        query = client.post(
            "/api/v1/metrics/payment_count/query",
            headers=headers,
            json={
                "dimensions": [],
                "filters": {},
                "start": "2025-01-01",
                "end": date.today().isoformat(),
            },
        )
        query.raise_for_status()
        query_body = query.json()
        print(f"metric query: columns={query_body['columns']} rows={len(query_body['rows'])}")
        if not query_body["rows"]:
            _fail("metric query returned no rows")

        answer = client.post(
            "/api/v1/qa/ask",
            headers=headers,
            json={"question": "回款笔数最近6个月趋势"},
        )
        answer.raise_for_status()
        answer_body = answer.json()
        print(
            f"qa: kind={answer_body['kind']} source={answer_body.get('data_source')} "
            f"chart={answer_body.get('chart', {}).get('type')}"
        )
        if answer_body["kind"] != "metric" or answer_body.get("data_source") != "doris":
            _fail("Q&A did not use the live metric path")

    print("M1 live E2E: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
