def test_system_settings_and_environment(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}

    view = client.get("/api/v1/system/settings", headers=headers)
    assert view.status_code == 200, view.text
    body = view.json()
    assert body["runtime"]["preview_limit"] == 200
    assert body["environment"]["database_name"].startswith("datapivot")

    updated = client.put(
        "/api/v1/system/settings",
        headers=headers,
        json={
            "sla_hours": 48,
            "ingestion_batch_size": 2000,
            "preview_limit": 100,
            "service_rate_limit_default": 30,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["sla_hours"] == 48

    view2 = client.get("/api/v1/system/settings", headers=headers)
    assert view2.json()["runtime"]["preview_limit"] == 100

    health = client.get("/api/v1/system/health", headers=headers)
    assert health.status_code == 200
    assert health.json()["database"] == "ok"
