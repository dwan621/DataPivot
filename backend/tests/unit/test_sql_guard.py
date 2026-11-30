import pytest

from app.integrations.sql_guard import SqlGuardError, validate_etl, validate_readonly


def test_readonly_guard_rejects_ddl():
    with pytest.raises(SqlGuardError):
        validate_readonly("DROP TABLE dwd_project", {"dwd_project"})


def test_readonly_guard_rejects_non_allowlisted_table():
    with pytest.raises(SqlGuardError):
        validate_readonly("SELECT * FROM secret_table", {"dwd_project"})


def test_readonly_guard_rejects_multi_statement():
    with pytest.raises(SqlGuardError):
        validate_readonly("SELECT * FROM dwd_project; DROP TABLE dwd_project", {"dwd_project"})


def test_readonly_guard_adds_limit():
    result = validate_readonly("SELECT * FROM dwd_project", {"dwd_project"})
    assert result.upper().endswith("LIMIT 200")


def test_etl_guard_accepts_insert_select():
    result = validate_etl(
        "INSERT INTO dws_project_monthly SELECT * FROM dwd_project"
    )
    assert result.upper().startswith("INSERT INTO")


def test_etl_guard_rejects_multi_statement():
    with pytest.raises(SqlGuardError):
        validate_etl("INSERT INTO a SELECT * FROM b; DROP TABLE b")


def test_etl_guard_rejects_update():
    with pytest.raises(SqlGuardError):
        validate_etl("UPDATE a SET x = 1")
