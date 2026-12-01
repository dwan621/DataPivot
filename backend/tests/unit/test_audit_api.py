def test_audit_list_detail_and_export(client, admin_token):
    from app.audit.service import AuditService
    from app.db import get_session_factory

    with get_session_factory()() as db:
        AuditService(db).record(
            actor_type="user",
            actor_id="tester",
            action="test.policy.action",
            resource_type="test",
            resource_id="1",
            after={"password": "secret", "name": "demo"},
        )

    headers = {"Authorization": f"Bearer {admin_token}"}
    listing = client.get(
        "/api/v1/audit-logs", headers=headers, params={"action": "test.policy.action"}
    )
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    assert len(items) == 1
    assert items[0]["after"]["password"] == "***"
    log_id = items[0]["id"]

    detail = client.get(f"/api/v1/audit-logs/{log_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["action"] == "test.policy.action"

    export = client.get(
        "/api/v1/audit-logs/export.csv",
        headers=headers,
        params={"action": "test.policy.action"},
    )
    assert export.status_code == 200
    assert "test.policy.action" in export.text
