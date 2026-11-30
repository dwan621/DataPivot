from app.integrations.doris_ddl import OdsColumnSpec, build_ods_ddl


def test_ods_ddl_contains_required_metadata():
    ddl = build_ods_ddl(
        "ods_project",
        [
            OdsColumnSpec("project_id", "VARCHAR(32)", False),
            OdsColumnSpec("budget_cost", "DECIMAL(18,2)", True),
        ],
    )
    assert "project_id VARCHAR(32) NOT NULL" in ddl
    assert "ods_load_time DATETIME" in ddl
    assert "ods_batch_id VARCHAR(64)" in ddl
    assert "ods_source VARCHAR(64)" in ddl
    assert "dt DATE NOT NULL" in ddl
    assert "DUPLICATE KEY(project_id)" in ddl
    assert "PARTITION BY RANGE(dt)" in ddl
    assert "dynamic_partition" in ddl
