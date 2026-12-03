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


def test_upgrade_creates_f1_foundation_tables(alembic_runner):
    alembic_runner.upgrade("head")
    tables = alembic_runner.table_names()
    assert {
        "departments",
        "user_departments",
        "function_resources",
        "role_function_resources",
        "approval_tickets",
        "approval_actions",
        "asset_directories",
        "data_assets",
        "favorites",
    } <= tables


def test_upgrade_creates_f2_workflow_tables(alembic_runner):
    alembic_runner.upgrade("head")
    tables = alembic_runner.table_names()
    assert {
        "business_domains",
        "workflows",
        "workflow_nodes",
        "workflow_edges",
        "workflow_schedules",
        "workflow_runs",
        "workflow_node_runs",
        "data_lakes",
        "quality_archive_configs",
        "file_import_tasks",
        "file_import_records",
        "metamodel_packages",
        "metamodels",
        "metamodel_relations",
        "standard_norms",
        "standard_norm_links",
        "data_element_categories",
        "data_elements",
        "code_table_categories",
        "code_tables",
        "code_table_items",
        "word_root_categories",
        "word_roots",
        "theme_domain_layers",
        "theme_domains",
        "table_layers",
        "design_models",
        "quality_tasks",
        "quality_task_runs",
        "quality_rule_results",
        "quality_issues",
        "quality_issue_data",
        "quality_whitelists",
        "special_tasks",
        "resource_folders",
        "resource_files",
        "udf_functions",
        "exploration_runs",
        "asset_permission_requests",
        "asset_grants",
        "service_directories",
        "applications",
        "api_subscriptions",
        "push_applications",
        "push_tasks",
        "push_deliveries",
    } <= tables


def test_upgrade_is_idempotent(alembic_runner):
    alembic_runner.upgrade("head")
    alembic_runner.upgrade("head")


def test_downgrade_then_upgrade(alembic_runner):
    alembic_runner.upgrade("head")
    alembic_runner.downgrade("base")
    alembic_runner.upgrade("head")
