"""Seed the DataPivot demo: catalog, ODS ingestion, metrics, APIs and standards.

Run after ``scripts/generate_seed.py`` has loaded the MySQL source database and
``app.seed`` has created roles/users::

    uv run python -m app.demo_seed
"""

from __future__ import annotations

from datetime import date
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session_factory
from app.demo_data import names
from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.scheduler.factory import build_scheduler
from app.modules.catalog.models import DataSource
from app.modules.catalog.service import CatalogService
from app.modules.ingestion.schemas import IngestionTaskCreate
from app.modules.ingestion.service import IngestionService
from app.modules.metrics.schemas import DimensionCreate, MetricCreate
from app.modules.metrics.service import MetricService
from app.modules.service_gateway.schemas import DataApiCreate
from app.modules.service_gateway.service import ServiceGateway
from app.modules.warehouse.schemas import EtlTaskCreate, WarehouseModelCreate
from app.modules.warehouse.service import EtlService, WarehouseService
from app.security.secrets import encrypt_secret


class DatasourcePayload(TypedDict):
    name: str
    host: str
    port: int
    database: str
    username: str
    password: str


DEMO_DATASOURCE = "demo-mysql"
INGEST_TABLES = [
    "project",
    "contract",
    "project_progress",
    "settlement",
    "payment",
    "cost",
]

WAREHOUSE_MODELS = [
    WarehouseModelCreate(
        name="dwd_project",
        layer="dwd",
        description="项目明细层：项目主数据、区域/业务线与计划日期",
        columns=[
            {"name": "project_id", "type": "VARCHAR(32)", "nullable": False},
            {"name": "project_code", "type": "VARCHAR(64)", "nullable": False},
            {"name": "project_name", "type": "VARCHAR(256)", "nullable": False},
            {"name": "org_id", "type": "VARCHAR(32)", "nullable": False},
            {"name": "region_code", "type": "VARCHAR(16)", "nullable": False},
            {"name": "business_line", "type": "VARCHAR(64)", "nullable": False},
            {"name": "customer_id", "type": "VARCHAR(32)", "nullable": False},
            {"name": "project_type", "type": "VARCHAR(64)", "nullable": False},
            {"name": "status", "type": "VARCHAR(32)", "nullable": False},
            {"name": "planned_start_date", "type": "DATE", "nullable": False},
            {"name": "planned_end_date", "type": "DATE", "nullable": False},
            {"name": "actual_start_date", "type": "DATE", "nullable": True},
            {"name": "actual_end_date", "type": "DATE", "nullable": True},
            {"name": "budget_cost", "type": "DECIMAL(18,2)", "nullable": False},
            {"name": "manager_name", "type": "VARCHAR(64)", "nullable": True},
            {"name": "created_at", "type": "DATETIME", "nullable": True},
            {"name": "updated_at", "type": "DATETIME", "nullable": True},
            {"name": "stat_month", "type": "DATE", "nullable": False},
        ],
        partition_column="stat_month",
        bucket_count=4,
        owner="engineer",
    ),
    WarehouseModelCreate(
        name="dws_project_monthly",
        layer="dws",
        description="项目月度汇总：按签约月份汇总合同额，供经营看板与指标使用",
        columns=[
            {"name": "project_id", "type": "VARCHAR(32)", "nullable": False},
            {"name": "stat_month", "type": "DATE", "nullable": False},
            {"name": "project_name", "type": "VARCHAR(256)", "nullable": True},
            {"name": "region_code", "type": "VARCHAR(16)", "nullable": True},
            {"name": "business_line", "type": "VARCHAR(64)", "nullable": True},
            {"name": "project_status", "type": "VARCHAR(32)", "nullable": True},
            {"name": "contract_amount", "type": "DECIMAL(18,2)", "nullable": False},
            {"name": "output_value", "type": "DECIMAL(18,2)", "nullable": False},
            {"name": "revenue", "type": "DECIMAL(18,2)", "nullable": False},
            {"name": "cost", "type": "DECIMAL(18,2)", "nullable": False},
        ],
        partition_column="stat_month",
        bucket_count=4,
        owner="engineer",
    ),
]

WAREHOUSE_ETL_TASKS = [
    EtlTaskCreate(
        name="etl_dwd_project",
        target_table="dwd_project",
        schedule_cron="0 2 * * *",
        sql="""
INSERT INTO dwd_project
SELECT project_id,
       project_code,
       project_name,
       org_id,
       region_code,
       business_line,
       customer_id,
       project_type,
       status,
       planned_start_date,
       planned_end_date,
       actual_start_date,
       actual_end_date,
       budget_cost,
       manager_name,
       created_at,
       updated_at,
       CAST(DATE_FORMAT(planned_start_date, '%Y-%m-01') AS DATE) AS stat_month
FROM ods_project
""".strip(),
    ),
    EtlTaskCreate(
        name="etl_dws_project_monthly",
        target_table="dws_project_monthly",
        schedule_cron="0 3 * * *",
        sql="""
INSERT INTO dws_project_monthly
SELECT p.project_id,
       CAST(DATE_FORMAT(c.sign_date, '%Y-%m-01') AS DATE) AS stat_month,
       MAX(p.project_name) AS project_name,
       MAX(p.region_code) AS region_code,
       MAX(p.business_line) AS business_line,
       MAX(p.status) AS project_status,
       SUM(c.contract_amount) AS contract_amount,
       0 AS output_value,
       0 AS revenue,
       0 AS cost
FROM ods_contract c
JOIN ods_project p ON p.project_id = c.project_id
GROUP BY p.project_id, CAST(DATE_FORMAT(c.sign_date, '%Y-%m-01') AS DATE)
""".strip(),
    ),
]

DIMENSIONS = [
    DimensionCreate(
        code="stat_month",
        name="统计月份",
        source_table="ods_contract",
        source_column="sign_date",
        type="date",
    ),
    DimensionCreate(
        code="region",
        name="区域",
        source_table="ods_project",
        source_column="region_code",
    ),
    DimensionCreate(
        code="business_line",
        name="业务线",
        source_table="ods_project",
        source_column="business_line",
    ),
    DimensionCreate(
        code="project_status",
        name="项目状态",
        source_table="ods_project",
        source_column="status",
    ),
]

_CONTRACT_SQL = """SELECT {{dimensions}}, SUM(contract_amount) AS contract_amount
FROM (
  SELECT DATE_FORMAT(c.sign_date, '%Y-%m-01') AS stat_month,
         p.region_code AS region,
         p.business_line AS business_line,
         p.status AS project_status,
         c.contract_amount
  FROM ods_contract c
  JOIN ods_project p ON p.project_id = c.project_id
  WHERE c.sign_date BETWEEN :start_month AND :end_month
) t
WHERE 1=1 {{filters}}
GROUP BY {{dimensions}}
ORDER BY {{dimensions}}"""

_OUTPUT_SQL = """SELECT {{dimensions}}, SUM(output_value) AS output_value
FROM (
  SELECT DATE_FORMAT(g.report_date, '%Y-%m-01') AS stat_month,
         p.region_code AS region,
         p.business_line AS business_line,
         p.status AS project_status,
         g.output_value
  FROM ods_project_progress g
  JOIN ods_project p ON p.project_id = g.project_id
  WHERE g.report_date BETWEEN :start_month AND :end_month
) t
WHERE 1=1 {{filters}}
GROUP BY {{dimensions}}
ORDER BY {{dimensions}}"""

_REVENUE_SQL = """SELECT {{dimensions}}, SUM(revenue_amount) AS revenue
FROM (
  SELECT DATE_FORMAT(s.settlement_date, '%Y-%m-01') AS stat_month,
         p.region_code AS region,
         p.business_line AS business_line,
         p.status AS project_status,
         s.revenue_amount
  FROM ods_settlement s
  JOIN ods_contract c ON c.contract_id = s.contract_id
  JOIN ods_project p ON p.project_id = c.project_id
  WHERE s.settlement_date BETWEEN :start_month AND :end_month
) t
WHERE 1=1 {{filters}}
GROUP BY {{dimensions}}
ORDER BY {{dimensions}}"""

_GROSS_MARGIN_SQL = """SELECT r.stat_month,
       (r.revenue - c.cost) / NULLIF(r.revenue, 0) AS gross_margin
FROM (
  SELECT DATE_FORMAT(s.settlement_date, '%Y-%m-01') AS stat_month,
         SUM(s.revenue_amount) AS revenue
  FROM ods_settlement s
  WHERE s.settlement_date BETWEEN :start_month AND :end_month
  GROUP BY 1
) r
JOIN (
  SELECT DATE_FORMAT(cs.cost_date, '%Y-%m-01') AS stat_month,
         SUM(cs.amount) AS cost
  FROM ods_cost cs
  WHERE cs.cost_date BETWEEN :start_month AND :end_month
  GROUP BY 1
) c ON r.stat_month = c.stat_month
ORDER BY r.stat_month"""

_COLLECTION_SQL = """SELECT pay.stat_month,
       pay.paid / NULLIF(con.contract, 0) AS collection_rate
FROM (
  SELECT DATE_FORMAT(payment_date, '%Y-%m-01') AS stat_month,
         SUM(payment_amount) AS paid
  FROM ods_payment
  WHERE payment_date BETWEEN :start_month AND :end_month
  GROUP BY 1
) pay
JOIN (
  SELECT DATE_FORMAT(sign_date, '%Y-%m-01') AS stat_month,
         SUM(contract_amount) AS contract
  FROM ods_contract
  WHERE sign_date BETWEEN :start_month AND :end_month
  GROUP BY 1
) con ON pay.stat_month = con.stat_month
ORDER BY pay.stat_month"""

_PROJECT_COUNT_SQL = """SELECT {{dimensions}}, COUNT(DISTINCT project_id) AS project_count
FROM (
  SELECT project_id,
         DATE_FORMAT(planned_start_date, '%Y-%m-01') AS stat_month,
         region_code AS region,
         business_line,
         status AS project_status
  FROM ods_project
) t
WHERE 1=1 {{filters}}
GROUP BY {{dimensions}}
ORDER BY {{dimensions}}"""

METRICS = [
    MetricCreate(
        code="contract_amount",
        name="合同额",
        type="atomic",
        description="按签约月份汇总的合同金额",
        sql_template=_CONTRACT_SQL,
        source_tables=["ods_contract", "ods_project"],
        owner="engineer",
        dimensions=["stat_month", "region", "business_line", "project_status"],
    ),
    MetricCreate(
        code="output_value",
        name="产值",
        type="atomic",
        description="按报工月份汇总的产值",
        sql_template=_OUTPUT_SQL,
        source_tables=["ods_project_progress", "ods_project"],
        owner="engineer",
        dimensions=["stat_month", "region", "business_line", "project_status"],
    ),
    MetricCreate(
        code="revenue",
        name="收入",
        type="derived",
        description="按结算月份汇总的收入",
        formula="SUM(revenue_amount)",
        sql_template=_REVENUE_SQL,
        source_tables=["ods_settlement", "ods_contract", "ods_project"],
        owner="analyst",
        dimensions=["stat_month", "region", "business_line", "project_status"],
    ),
    MetricCreate(
        code="gross_margin",
        name="毛利率",
        type="derived",
        description="（收入 - 成本）/ 收入",
        formula="(revenue - cost) / revenue",
        sql_template=_GROSS_MARGIN_SQL,
        source_tables=["ods_settlement", "ods_cost"],
        owner="analyst",
        dimensions=["stat_month"],
    ),
    MetricCreate(
        code="collection_rate",
        name="回款率",
        type="derived",
        description="回款金额 / 合同金额",
        formula="payments / contract_amount",
        sql_template=_COLLECTION_SQL,
        source_tables=["ods_payment", "ods_contract"],
        owner="analyst",
        dimensions=["stat_month"],
    ),
    MetricCreate(
        code="project_count",
        name="项目数量",
        type="atomic",
        description="按状态统计的项目数量",
        sql_template=_PROJECT_COUNT_SQL,
        source_tables=["ods_project"],
        owner="engineer",
        dimensions=["stat_month", "region", "business_line", "project_status"],
    ),
]

SQL_API_TEMPLATE = """SELECT region_code, COUNT(*) AS project_count
FROM ods_project
WHERE planned_start_date BETWEEN :start AND :end
GROUP BY region_code
ORDER BY region_code"""


def _datasource_payload() -> DatasourcePayload:
    settings = get_settings()
    url = make_url(settings.mysql_source_url)
    return {
        "name": DEMO_DATASOURCE,
        "host": url.host or "127.0.0.1",
        "port": url.port or 3306,
        "database": url.database or "datapivot_source",
        "username": url.username or "datapivot_src",
        "password": url.password or "datapivot_src",
    }


def _ensure_datasource(db: Session) -> DataSource:
    payload = _datasource_payload()
    datasource = db.scalar(select(DataSource).where(DataSource.name == DEMO_DATASOURCE))
    if datasource is not None:
        datasource.host = payload["host"]
        datasource.port = payload["port"]
        datasource.database = payload["database"]
        datasource.username = payload["username"]
        datasource.password_enc = encrypt_secret(payload["password"])
        db.commit()
        db.refresh(datasource)
        return datasource
    datasource = DataSource(
        name=payload["name"],
        type="mysql",
        host=payload["host"],
        port=payload["port"],
        database=payload["database"],
        username=payload["username"],
        password_enc=encrypt_secret(payload["password"]),
        status="active",
    )
    db.add(datasource)
    db.commit()
    db.refresh(datasource)
    return datasource


def _seed_dimensions(service: MetricService) -> None:
    existing = {dimension.code for dimension in service.list_dimensions()}
    for payload in DIMENSIONS:
        if payload.code in existing:
            continue
        service.create_dimension(payload)
        print(f"dimension created: {payload.code}")


def _seed_metrics(service: MetricService) -> None:
    existing = {metric.code for metric in service.list_metrics(limit=200, offset=0)[0]}
    for payload in METRICS:
        if payload.code in existing:
            continue
        service.create_metric(payload)
        print(f"metric created: {payload.code}")


def _ingest(db: Session, datasource: DataSource, doris: DorisClient) -> None:
    service = IngestionService(db, doris=doris)
    existing = {task.name for task in service.list_tasks(limit=200, offset=0)[0]}
    for table in INGEST_TABLES:
        name = f"demo_ingest_{table}"
        target = f"ods_{table}"
        if name not in existing:
            service.create_task(
                IngestionTaskCreate(
                    name=name,
                    datasource_id=str(datasource.id),
                    source_table=table,
                    target_table=target,
                    mode="full",
                )
            )
        task = next(
            item for item in service.list_tasks(limit=200, offset=0)[0] if item.name == name
        )
        if doris.table_exists(target):
            doris.execute(f"TRUNCATE TABLE {target}")
        run = service.run_task(str(task.id), "demo")
        print(f"ingested {table} -> {target}: {run.status} ({run.rows_written} rows)")


def _seed_quality(db: Session, doris: DorisClient) -> None:
    from app.modules.governance.schemas import QualityRuleCreate
    from app.modules.governance.service import GovernanceService

    service = GovernanceService(db, doris)
    existing = {rule.name for rule in service.list_rules(limit=200, offset=0)[0]}
    rules = [
        QualityRuleCreate(
            name="demo_contract_amount_not_null",
            table_name="ods_contract",
            column_name="contract_amount",
            rule_type="not_null",
            owner="engineer",
        ),
        QualityRuleCreate(
            name="demo_project_status_enum",
            table_name="ods_project",
            column_name="status",
            rule_type="enum",
            config={"values": names.PROJECT_STATUSES},
            owner="engineer",
        ),
    ]
    for payload in rules:
        if payload.name in existing:
            continue
        rule = service.create_rule(payload)
        result = service.run_rule(str(rule.id))
        print(f"quality rule {payload.name}: passed={result.passed}")


def _seed_standards(db: Session) -> None:
    from app.modules.governance.schemas import StandardDictCreate
    from app.modules.governance.service import GovernanceService

    service = GovernanceService(db, DorisClient(get_settings()))
    existing = {item.code for item in service.list_dicts()}
    dicts = [
        StandardDictCreate(code="PROJECT_STATUS", name="项目状态", description="项目生命周期状态"),
        StandardDictCreate(code="CONTRACT_TYPE", name="合同类型", description="合同业务分类"),
        StandardDictCreate(code="PAYMENT_TYPE", name="回款类型", description="回款方式分类"),
    ]
    for payload in dicts:
        if payload.code in existing:
            continue
        service.create_dict(payload)
        print(f"standard dict created: {payload.code}")


def _seed_apis(db: Session) -> None:
    gateway = ServiceGateway(db)
    existing = {api.code for api in gateway.list_apis(limit=200, offset=0)[0]}
    apis = [
        DataApiCreate(
            name="项目合同额查询",
            code="project_contract_api",
            type="metric",
            metric_code="contract_amount",
            cache_ttl=60,
            rate_limit_per_min=60,
        ),
        DataApiCreate(
            name="区域项目数量查询",
            code="project_region_sql_api",
            type="sql",
            sql_template=SQL_API_TEMPLATE,
            params_schema={
                "start": {"type": "date", "required": True},
                "end": {"type": "date", "required": True},
            },
            cache_ttl=30,
            rate_limit_per_min=30,
        ),
    ]
    for payload in apis:
        if payload.code not in existing:
            gateway.create_api(payload)
            print(f"data api created: {payload.code}")
    if not gateway.list_keys():
        key = gateway.create_key("demo-console", "admin")
        print(f"API key (store it now): {key.key}")


def _seed_warehouse(db: Session, doris: DorisClient) -> None:
    warehouse = WarehouseService(db, doris)
    existing_models = {model.name for model in warehouse.list_models(200, 0)[0]}
    for payload in WAREHOUSE_MODELS:
        if payload.name in existing_models:
            continue
        model = warehouse.create_model(payload)
        try:
            warehouse.create_table(str(model.id))
            print(f"warehouse table created: {model.name}")
        except Exception as exc:  # pragma: no cover - operational entry point
            print(f"warehouse table skipped: {model.name}: {exc}")

    etl = EtlService(db, doris, build_scheduler(db, doris))
    existing_tasks = {task.name for task in etl.list_tasks(200, 0)[0]}
    for etl_payload in WAREHOUSE_ETL_TASKS:
        if etl_payload.name in existing_tasks:
            continue
        task = etl.create_task(etl_payload)
        try:
            etl.publish(str(task.id))
            run = etl.run(str(task.id))
            print(f"etl task {task.name}: {run.status}")
        except Exception as exc:  # pragma: no cover - operational entry point
            print(f"etl task skipped: {task.name}: {exc}")


def seed_demo() -> None:
    settings = get_settings()
    doris = DorisClient(settings)
    with get_session_factory()() as db:
        datasource = _ensure_datasource(db)
        catalog = CatalogService(db)
        synced = catalog.sync_datasource(str(datasource.id))
        print(f"catalog synced: {synced.tables} tables / {synced.columns} columns")

        _ingest(db, datasource, doris)

        metrics = MetricService(db, doris)
        _seed_dimensions(metrics)
        _seed_metrics(metrics)

        _seed_quality(db, doris)
        _seed_standards(db)
        _seed_apis(db)
        _seed_warehouse(db, doris)

    print("demo seed complete")
    print("login: admin / 123456")
    print(f"dashboard window end: {date.today().isoformat()}")


if __name__ == "__main__":
    try:
        seed_demo()
    except ApiError as exc:
        raise SystemExit(f"demo seed failed: {exc.message}") from exc
    except Exception as exc:  # pragma: no cover - operational entry point
        raise SystemExit(f"demo seed failed: {exc}") from exc
