def test_upgrade_creates_auth_tables(alembic_runner):
    alembic_runner.upgrade("head")
    tables = alembic_runner.table_names()
    assert {
        "users",
        "roles",
        "permissions",
        "role_permissions",
        "user_roles",
        "audit_logs",
        "system_settings",
    } <= tables


def test_upgrade_is_idempotent(alembic_runner):
    alembic_runner.upgrade("head")
    alembic_runner.upgrade("head")


def test_downgrade_then_upgrade(alembic_runner):
    alembic_runner.upgrade("head")
    alembic_runner.downgrade("base")
    alembic_runner.upgrade("head")
