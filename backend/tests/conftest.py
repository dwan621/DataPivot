import os
from collections.abc import Iterator
from pathlib import Path

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("APP_VERSION", "0.1.0-test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://datapivot:datapivot@127.0.0.1:55434/datapivot_test",
)
os.environ.setdefault(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://datapivot:datapivot@127.0.0.1:55434/datapivot_test",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("CORS_ORIGINS", '["http://localhost:5173"]')
os.environ.setdefault("CAPTCHA_ENABLED", "false")
os.environ.setdefault("REQUIRE_DEPARTMENT_SELECTION", "false")
os.environ.setdefault("REGISTRATION_ENABLED", "false")
os.environ.setdefault("REALTIME_POLLER_ENABLED", "false")

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from alembic import command
from app.main import create_app
from app.modules.admin.health import get_checks

BACKEND_ROOT = Path(__file__).resolve().parents[1]
TRUNCATE_SQL = (
    "TRUNCATE audit_logs, data_policies, system_settings, datasources, "
    "table_assets, column_assets, "
    "lineage_edges, user_roles, role_permissions, users, roles, "
    "permissions, departments, user_departments, function_resources, "
    "role_function_resources, approval_tickets, approval_actions, "
    "asset_directories, data_assets, favorites, business_domains, "
    "workflows, workflow_nodes, workflow_edges, workflow_schedules, "
    "workflow_runs, workflow_node_runs, data_lakes, "
    "quality_archive_configs, file_import_tasks, file_import_records, "
    "metamodel_relations, metamodels, metamodel_packages, "
    "standard_norms, standard_norm_links, data_element_categories, data_elements, "
    "code_table_categories, code_tables, code_table_items, word_root_categories, word_roots, "
    "design_models, table_layers, theme_domains, theme_domain_layers, "
    "quality_tasks, quality_task_runs, quality_rule_results, quality_issues, "
    "quality_issue_data, quality_whitelists, special_tasks, "
    "resource_folders, resource_files, udf_functions, exploration_runs, "
    "asset_permission_requests, asset_grants, service_directories, "
    "applications, api_subscriptions, push_applications, push_tasks, push_deliveries CASCADE"
)


class AlembicRunner:
    def __init__(self, url: str) -> None:
        if "test" not in url:
            raise RuntimeError("TEST_DATABASE_URL must point at a test database")
        self.url = url
        self.config = Config(str(BACKEND_ROOT / "alembic.ini"))
        self.config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        self.config.set_main_option("sqlalchemy.url", url)

    def upgrade(self, revision: str) -> None:
        command.upgrade(self.config, revision)

    def downgrade(self, revision: str) -> None:
        command.downgrade(self.config, revision)

    def table_names(self) -> set[str]:
        engine = create_engine(self.url)
        try:
            with engine.connect() as connection:
                rows = connection.execute(
                    text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                ).scalars()
                return set(rows.all())
        finally:
            engine.dispose()

    def reset(self) -> None:
        engine = create_engine(self.url, isolation_level="AUTOCOMMIT")
        try:
            with engine.connect() as connection:
                connection.execute(text("DROP SCHEMA public CASCADE"))
                connection.execute(text("CREATE SCHEMA public"))
        finally:
            engine.dispose()


@pytest.fixture
def alembic_runner() -> Iterator[AlembicRunner]:
    runner = AlembicRunner(os.environ["TEST_DATABASE_URL"])
    runner.reset()
    yield runner
    runner.reset()


@pytest.fixture
def app():
    application = create_app()
    application.dependency_overrides[get_checks] = lambda: {
        "database": lambda: None,
        "redis": lambda: None,
    }
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    return TestClient(app)



def ensure_schema() -> None:
    runner = AlembicRunner(os.environ["TEST_DATABASE_URL"])
    runner.upgrade("head")


@pytest.fixture(scope="session", autouse=True)
def _migrate_test_db():
    runner = AlembicRunner(os.environ["TEST_DATABASE_URL"])
    runner.reset()
    runner.upgrade("head")
    yield


@pytest.fixture
def seeded_user():
    from app.db import get_session_factory
    from app.models import Permission, Role, User
    from app.security.passwords import hash_password

    ensure_schema()
    with get_session_factory()() as db:
        db.execute(
            text(
                TRUNCATE_SQL
            )
        )
        permission = Permission(code="ops:read", name="Ops read", type="action")
        role = Role(code="ops", name="数据运维", permissions=[permission])
        user = User(
            username="ops",
            password_hash=hash_password("123456"),
            display_name="Ops",
            roles=[role],
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        yield user
        db.execute(
            text(
                TRUNCATE_SQL
            )
        )
        db.commit()


class SeedRunner:
    def __call__(self) -> None:
        from app.seed import seed

        seed()

    def user_count(self) -> int:
        from sqlalchemy import func, select

        from app.db import get_session_factory
        from app.models import User

        with get_session_factory()() as db:
            return int(db.scalar(select(func.count()).select_from(User)) or 0)


@pytest.fixture
def seed_runner():
    from app.db import get_session_factory

    ensure_schema()
    with get_session_factory()() as db:
        db.execute(
            text(
                TRUNCATE_SQL
            )
        )
        db.commit()

    runner = SeedRunner()
    yield runner

    with get_session_factory()() as db:
        db.execute(
            text(
                TRUNCATE_SQL
            )
        )
        db.commit()



@pytest.fixture
def admin_token(client, seed_runner):
    seed_runner()
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "123456"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture
def db_session():
    ensure_schema()
    from app.db import get_session_factory

    with get_session_factory()() as session:
        yield session
