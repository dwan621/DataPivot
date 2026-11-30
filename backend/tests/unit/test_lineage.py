from app.integrations.lineage import parse_lineage


def test_lineage_resolves_cte_and_aliases():
    result = parse_lineage(
        "WITH p AS (SELECT project_id FROM ods_project) "
        "INSERT INTO dwd_project "
        "SELECT p.project_id FROM p JOIN ods_contract c ON c.project_id = p.project_id"
    )
    assert {"ods_project", "ods_contract", "dwd_project"} <= set(result.tables)
    assert all(edge.target == "dwd_project" for edge in result.edges)
    assert {edge.source for edge in result.edges} >= {"ods_project", "ods_contract"}


def test_select_lineage_has_no_target_edge():
    result = parse_lineage("SELECT * FROM dwd_project")
    assert result.tables == ["dwd_project"]
    assert result.edges == []


def test_lineage_service_records_and_walks(db_session):
    from app.modules.catalog.lineage_service import LineageService

    service = LineageService(db_session)
    service.record(
        "INSERT INTO dwd_project SELECT * FROM ods_project",
        job_id="job-lineage-test",
    )
    graph = service.upstream("dwd_project")
    assert "ods_project" in graph.nodes
    assert any(edge["source"] == "ods_project" for edge in graph.edges)
